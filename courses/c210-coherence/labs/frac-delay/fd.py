#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Fractional delay filters: design them, measure their error, and run them bit for bit.

Frequencies are in cycles per sample (the sample rate is 1), so the edge of an RF-ADC's decimation
passband is 0.4. Delays are in samples. Every filter here has a fixed delay of `bulk` samples on top
of the one you ask for; all channels share it, so it does not matter.

    python3 fd.py            error of each design against length
    python3 fd.py --write    design the Farrow filter again and rewrite rtl/farrow_pkg.vhd and .sv
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fx import round_shift, sat, to_fix  # noqa: E402

COEF_W, COEF_F = 18, 16          # coefficients: Q2.16, from -2 to just under 2
DATA_W = 16                      # samples: Q1.15


# --------------------------------------------------------------------------- design
def sinc_taps(delay, n=16, beta=6.0):
    """Windowed sinc: the ideal filter, cut to n taps and tapered by a Kaiser window."""
    bulk = n // 2
    k = np.arange(n)
    offset = (k - bulk - delay) / (n / 2)                     # the window moves with the delay
    window = np.i0(beta * np.sqrt(np.clip(1 - offset**2, 0, None))) / np.i0(beta)
    h = np.sinc(k - bulk - delay) * window
    return h / h.sum()                                        # exact at 0 Hz


def lagrange_taps(delay, n=4):
    """The polynomial through n neighbouring samples. Very good near 0 Hz, poor near the edge."""
    d = n // 2 + delay
    k = np.arange(n)
    return np.array([np.prod([(d - j) / (i - j) for j in k if j != i]) for i in k])


def fit_taps(want, n=16, band=0.4, points=201):
    """Least squares: the n complex taps whose response is nearest `want(f)` for |f| <= band.

    `want` is any complex response: a delay, a gain that changes across the band, a phase, or all of
    them at once. Real taps come out only if want(-f) is the conjugate of want(f).
    """
    f = np.linspace(-band, band, points)
    k = np.arange(n)
    a = np.exp(-2j * np.pi * np.outer(f, k))
    b = np.asarray(want(f)) * np.exp(-2j * np.pi * f * (n // 2))
    return np.linalg.lstsq(a, b, rcond=None)[0]


def delay_response(delay):
    return lambda f: np.exp(-2j * np.pi * f * delay)


def farrow_matrix(n=12, order=4, band=0.33, points=81, mus=21):
    """Branch filters C[p][k] so that tap k at delay mu is the sum over p of C[p][k] mu**p.

    One least squares fit over every frequency and every delay from -0.5 to 0.5.
    """
    f = np.linspace(-band, band, points)
    mu = np.linspace(-0.5, 0.5, mus)
    k = np.arange(n)
    ff, mm = (v.ravel() for v in np.meshgrid(f, mu))
    e = np.exp(-2j * np.pi * np.outer(ff, k))
    a = np.concatenate([e * mm[:, None] ** p for p in range(order + 1)], axis=1)
    b = np.exp(-2j * np.pi * ff * (n // 2 + mm))
    c = np.linalg.lstsq(np.vstack([a.real, a.imag]), np.concatenate([b.real, b.imag]), rcond=None)[0]
    return c.reshape(order + 1, n)


# --------------------------------------------------------------------------- measure
def response(h, f):
    return np.exp(-2j * np.pi * np.outer(f, np.arange(len(h)))) @ np.asarray(h)


def worst_error_db(h, want, band=0.4, points=801):
    """Largest |achieved - wanted| over the band, in dB below the signal."""
    f = np.linspace(-band, band, points)
    target = np.asarray(want(f)) * np.exp(-2j * np.pi * f * (len(h) // 2))
    return float(20 * np.log10(np.max(np.abs(response(h, f) - target))))


# --------------------------------------------------------------------------- bit-true models
def quantize(h):
    """Complex taps to the two lists of 18-bit integers the hardware holds."""
    h = np.asarray(h, dtype=complex)
    return to_fix(h.real, COEF_W, COEF_F), to_fix(h.imag, COEF_W, COEF_F)


def cfir(xi, xq, hr, hi):
    """rtl/cfir: complex samples through complex taps, rounded and clamped. All integers."""
    xi, xq, hr, hi = (np.asarray(v, dtype=np.int64) for v in (xi, xq, hr, hi))
    n = len(xi)
    re = np.convolve(xi, hr)[:n] - np.convolve(xq, hi)[:n]
    im = np.convolve(xi, hi)[:n] + np.convolve(xq, hr)[:n]
    return sat(round_shift(re, COEF_F), DATA_W), sat(round_shift(im, COEF_F), DATA_W)


GUARD = 4                # extra fraction bits kept inside the Farrow structure
MU_F = 16                # mu: Q0.16, from -0.5 to just under 0.5


def farrow(x, mu, c):
    """rtl/farrow: one real stream. `mu` is one integer per sample (or one for all)."""
    x = np.asarray(x, dtype=np.int64)
    mu = np.broadcast_to(np.asarray(mu, dtype=np.int64), x.shape)
    b = [round_shift(np.convolve(x, row)[: len(x)], COEF_F - GUARD) for row in np.asarray(c, dtype=np.int64)]
    acc = b[-1]
    for lower in b[-2::-1]:
        acc = lower + round_shift(acc * mu, MU_F)
    return sat(round_shift(acc, GUARD), DATA_W)


FARROW_N, FARROW_P, FARROW_BAND = 12, 4, 0.33
FARROW_COEFS = to_fix(farrow_matrix(FARROW_N, FARROW_P, FARROW_BAND), COEF_W, COEF_F)


# --------------------------------------------------------------------------- command line
def table():
    want = delay_response(0.5)
    print("worst error for a delay of half a sample, dB below the signal")
    print(f"{'taps':>6s}{'':4s}{'band to 0.33 fs':^31s}{'':3s}{'band to 0.40 fs':^31s}")
    print(f"{'':6s}" + f"{'Lagrange':>11s}{'sinc':>10s}{'fitted':>11s}{'':3s}" * 2)
    for n in (4, 8, 12, 16, 24, 32):
        row = f"{n:6d}"
        for band in (0.33, 0.4):
            # the best Kaiser window for this length and band, found by trying
            sinc = min(worst_error_db(sinc_taps(0.5, n, beta), want, band) for beta in np.arange(0, 20, 0.5))
            fit = worst_error_db(fit_taps(want, n, band), want, band)
            row += f"{worst_error_db(lagrange_taps(0.5, n), want, band):11.1f}{sinc:10.1f}{fit:11.1f}{'':3s}"
        print(row)
    q = [v / 2**COEF_F for v in quantize(fit_taps(want, 16, 0.33))]
    print(f"16 fitted taps to 0.33 fs in 18 bits: {worst_error_db(q[0] + 1j * q[1], want, 0.33):.1f} dB")
    c = FARROW_COEFS / 2**COEF_F
    worst = max(worst_error_db((c * (m ** np.arange(FARROW_P + 1))[:, None]).sum(axis=0), delay_response(m), FARROW_BAND)
                for m in np.linspace(-0.5, 0.5, 41))
    print(f"Farrow, {FARROW_N} taps, {FARROW_P + 1} branches, to {FARROW_BAND} fs, any delay: {worst:.1f} dB")


def write():
    here = Path(__file__).resolve().parent / "rtl"
    rows = [[int(v) for v in r] for r in FARROW_COEFS]
    head = ("SPDX-FileCopyrightText: 2026 Apexia LLC", "SPDX-License-Identifier: MIT", "",
            "Written by fd.py --write. Farrow branch filters: row p holds the taps that multiply mu**p.",
            f"Q2.16, fitted for delays of -0.5 to 0.5 samples up to {FARROW_BAND} of the sample rate.")
    body = ",\n".join("    (\n" + ",\n".join(f"      {v}" for v in r) + "\n    )" for r in rows)
    (here / "farrow_pkg.vhd").write_text("\n".join(f"-- {t}".rstrip() for t in head) + f"""

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

package farrow_pkg is

  constant FARROW_N : positive := {FARROW_N};
  constant FARROW_P : positive := {FARROW_P};

  type coef_table is array(0 to FARROW_P, 0 to FARROW_N - 1) of integer;

  constant FARROW_C : coef_table :=
  (
{body}
  );

end package farrow_pkg;
""")
    flat = [v for r in rows for v in r]
    lits = [f"{'-' if v < 0 else ''}18'sd{abs(v)}" for v in flat]
    lines = ",\n".join("      " + ", ".join(lits[i:i + FARROW_N]) for i in range(0, len(lits), FARROW_N))
    (here / "farrow_pkg.sv").write_text("\n".join(f"// {t}".rstrip() for t in head) + f"""
// Packed with row 0, tap 0 in the top bits: coefficient (p, k) is C[((P - p) * N + N - 1 - k) * 18 +: 18].
package farrow_pkg;
  localparam int N = {FARROW_N};
  localparam int P = {FARROW_P};
  localparam logic [(P+1)*N*18-1:0] C = {{
{lines}
  }};
endpackage
""")


if __name__ == "__main__":
    write() if "--write" in sys.argv else table()
