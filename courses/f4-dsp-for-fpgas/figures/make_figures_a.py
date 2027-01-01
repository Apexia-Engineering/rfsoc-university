#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Figures for F4 modules 1 to 6. Every one comes from the models in ../labs, so it can be rebuilt.

    python3 figures/make_figures_a.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy import signal

HERE = Path(__file__).resolve().parent
LABS = HERE.parent / "labs"
sys.path[:0] = [str(LABS), *(str(LABS / d) for d in ("fixed-point", "fir", "cic", "polyphase", "nco", "fft"))]
import cic  # noqa: E402
import coeffs  # noqa: E402
import fft_model  # noqa: E402
import fx  # noqa: E402
import nco  # noqa: E402
import polyphase  # noqa: E402


def save(name: str, fig: dict) -> None:
    (HERE / f"{name}.json").write_text(json.dumps(fig, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")
    print(name, sum(len(s["y"]) for s in fig.get("series", [])), "points")


def r(a, digits: int = 2) -> list[float]:
    return [round(float(v), digits) for v in a]


def tone(n: int, bin_: float, amp: float, phase: float = 0.3) -> np.ndarray:
    return amp * np.sin(2 * np.pi * bin_ * np.arange(n) / n + phase)


# ---------------------------------------------------------------- module 1
def truncation() -> None:
    """12-bit data cut to 8 bits: the offset shows as a line at 0 Hz."""
    n, x = 4096, fx.to_fix(tone(4096, 611, 0.7), 12, 11)
    series = []
    for mode, name in (("trunc", "Truncated"), ("half_even", "Rounded to even")):
        y = fx.rshift(x, 4, mode)
        _, db = fx.spectrum_dbfs(y, 128)
        series.append({"name": name, "x0": 0, "dx": 1 / n, "y": r(np.maximum(db, -130))})
    dc = series[0]["y"][0]
    save("fix-truncation", {
        "settings": "N 4096 · HANN · 12-BIT DATA CUT TO 8 BITS",
        "x": {"label": "Frequency (cycles per sample)", "min": 0, "max": 0.5},
        "y": {"label": "Level (dBFS)", "min": -120, "max": 5},
        "series": series, "marks": [{"x": 0, "y": dc, "label": f"0 Hz: {dc:.1f} dBFS"}],
    })


def overflow() -> None:
    bits, n = 12, 4096
    x = np.rint(tone(n, 101, 10 ** (1 / 20)) * 2**11).astype(np.int64)
    lines = {"Wraps": fx.wrap(x, bits), "Saturates": fx.saturate(x, bits)}
    save("fix-overflow-time", {
        "settings": "12 BITS · SINE AT +1 dBFS · 90 SAMPLES",
        "x": {"label": "Sample", "min": 0, "max": 89},
        "y": {"label": "Code", "min": -2600, "max": 2600},
        "series": [{"name": k, "x0": 0, "dx": 1, "y": [int(v) for v in y[:90]]} for k, y in lines.items()],
        "lines": [{"y": 2047, "label": "largest code"}, {"y": -2048}],
    })
    save("fix-overflow-spectrum", {
        "settings": "N 4096 · HANN · 12 BITS · SINE AT +1 dBFS",
        "x": {"label": "Frequency (cycles per sample)", "min": 0, "max": 0.5},
        "y": {"label": "Level (dBFS)", "min": -120, "max": 8},
        "series": [{"name": k, "x0": 0, "dx": 1 / n, "y": r(fx.spectrum_dbfs(y, 2**11)[1])} for k, y in lines.items()],
    })


# ---------------------------------------------------------------- module 3
def fir_response() -> None:
    h, hi = coeffs.design(64)
    series = []
    for name, c in (("Double precision", h), ("16-bit coefficients", hi / 2**15), ("10-bit coefficients", np.rint(h * 2**9) / 2**9)):
        f, resp = signal.freqz(c, worN=1024, fs=1.0)
        series.append({"name": name, "x0": 0, "dx": round(float(f[1]), 9), "y": r(20 * np.log10(np.abs(resp) + 1e-12), 1)})
    save("fir-response", {
        "settings": "64 TAPS · PASS TO 0.1 fs · STOP FROM 0.25 fs",
        "x": {"label": "Frequency (fraction of the sample rate)", "min": 0, "max": 0.5},
        "y": {"label": "Gain (dB)", "min": -190, "max": 10}, "series": series,
    })


# ---------------------------------------------------------------- module 4
def cic_wrap() -> None:
    """A slow sine through the CIC: the last integrator wraps, the output does not care."""
    n = 64 * 16
    x = fx.to_fix(0.95 * np.sin(2 * np.pi * 2.5 * np.arange(n) / n), 16, 15)
    y, last = cic.hardware(x, 16, 16, 4)
    save("cic-wrap", {
        "settings": "R 16 · N 4 · 32-BIT REGISTERS · SIMULATED",
        "x": {"label": "Input sample", "min": 0, "max": n},
        "y": {"label": "Value (fraction of the 32-bit range)", "min": -1.1, "max": 1.1},
        "series": [{"name": "Last integrator", "x0": 0, "dx": 1, "y": r(last / 2**31, 3)},
                   {"name": "Output after the combs", "x": [16 * k + 15 for k in range(len(y))], "y": r(y / 2**31, 4)}],
    })


def polyphase_order() -> None:
    h = polyphase.design()
    m = polyphase.M
    swapped = np.array([h[j * m + m - 1 - p] for j in range(len(h) // m) for p in range(m)])
    series = []
    for name, c in (("Right order", h), ("Commutator reversed", swapped)):
        f, resp = signal.freqz(c / 2**15, worN=1024, fs=1.0)
        series.append({"name": name, "x0": 0, "dx": round(float(f[1]), 9), "y": r(20 * np.log10(np.abs(resp) + 1e-12), 1)})
    save("polyphase-order", {
        "settings": "64 TAPS · DECIMATE BY 4 · RESPONSE BEFORE DECIMATION",
        "x": {"label": "Frequency (fraction of the input rate)", "min": 0, "max": 0.5},
        "y": {"label": "Gain (dB)", "min": -100, "max": 10}, "series": series,
        "bands": [{"x0": 0, "x1": 0.1, "label": "pass band"}],
    })


# ---------------------------------------------------------------- module 5
def nco_spectra() -> None:
    n, k = 4096, 409
    for name, ftw_bins, dither, title in (("nco-spurs", k + 7 / 16, False, None), ("nco-clean", 412, False, None)):
        ftw = int(ftw_bins * 2**20)
        out = []
        for d, label in ((False, "10 phase bits"), (True, "with phase dither")):
            c, s = nco.nco(n, ftw, 10, 16, dither=d)
            w = signal.get_window("blackmanharris", n, fftbins=True)
            spec = np.abs(np.fft.fft((c + 1j * s) * w)) / (32767 * w.sum())
            out.append({"name": label, "x0": 0, "dx": 1 / n, "y": r(20 * np.log10(np.maximum(spec, 1e-7)))})
        if name == "nco-clean":
            out = [{k2: v for k2, v in out[0].items() if k2 != "name"}]
        save(name, {
            "settings": f"N 4096 · BLACKMAN-HARRIS · TUNING WORD 0x{ftw:08X}",
            "x": {"label": "Frequency (fraction of the clock rate)", "min": 0, "max": 1},
            "y": {"label": "Level (dBc)", "min": -140, "max": 5}, "series": out,
        })


# ---------------------------------------------------------------- module 6
def floors() -> None:
    n = [2**k for k in range(6, 17)]
    def q(bits: float) -> list[float]:
        return [round(-(fx.ideal_snr_db(bits) + 10 * np.log10(v) - 10 * np.log10(1.5)), 2) for v in n]
    def own(w: int) -> float:
        return round(10 * np.log10(fft_model.noise_lsb2(256) / 2 ** (2 * (w - 1))), 2)
    def both(bits: int, w: int) -> list[float]:
        # The Hann window takes 6 dB off a tone before the FFT, so the FFT's own noise counts 4 times more.
        return [round(10 * np.log10(10 ** (a / 10) + 4 * 10 ** (own(w) / 10)), 2) for a in q(bits)]
    save("fft-floor", {
        "settings": "COMPLEX INPUT · HANN · dBFS PER BIN · ARITHMETIC",
        "x": {"label": "FFT length", "log": True, "min": 64, "max": 65536, "ticks": [64, 256, 1024, 4096, 16384, 65536]},
        "y": {"label": "Mean noise floor (dBFS per bin)", "min": -150, "max": -80},
        "series": [{"name": "16-bit data, perfect FFT", "x": n, "y": q(16), "dash": True},
                   {"name": "16-bit data, 16-bit FFT", "x": n, "y": both(16, 16)},
                   {"name": "16-bit data, 24-bit FFT", "x": n, "y": both(16, 24)}],
    })


def spectra_12bit() -> None:
    """One record, two FFT lengths: what 12 ideal bits look like."""
    series = []
    for n in (4096,):
        x = fx.to_fix(tone(n, 611.3, 0.99), 12, 11)
        f, db = fx.spectrum_dbfs(x, 2**11)
        series.append({"x0": 0, "dx": 1 / n, "y": r(np.maximum(db, -140))})
        floor = 10 * np.log10(np.mean(10 ** (np.delete(db, slice(560, 660)) / 10)))
        print("  mean floor", round(float(floor), 2))
    save("fft-12bit", {
        "settings": "N 4096 · HANN · IDEAL 12-BIT SINE AT -0.1 dBFS",
        "x": {"label": "Frequency (cycles per sample)", "min": 0, "max": 0.5},
        "y": {"label": "Level (dBFS per bin)", "min": -140, "max": 5}, "series": series,
    })


def fft_overflow() -> None:
    """The same tone through a fixed-point FFT that does not scale in its first two stages."""
    n = 1024
    t = np.arange(n)
    rng = np.random.default_rng(12)
    hiss = rng.normal(0, 20, n) + 1j * rng.normal(0, 20, n)
    z = np.rint(0.5 * 32767 * np.exp(2j * np.pi * 100 * t / n) + 300 * np.exp(2j * np.pi * 333 * t / n) + hiss)
    re, im = z.real.astype(np.int64), z.imag.astype(np.int64)
    out = {}
    for label, skip in (("Scaled at every stage", 0), ("No scaling in the first two", 2)):
        a, b, d, stage = re.copy(), im.copy(), n // 2, 0
        while d >= 1:
            a, b = a.reshape(-1, 2, d), b.reshape(-1, 2, d)
            cut = 0 if stage < skip else 1
            s = [fx.wrap(fx.rshift(v[:, 0] + v[:, 1], cut), 16) for v in (a, b)]
            m = [fx.wrap(fx.rshift(v[:, 0] - v[:, 1], cut), 16) for v in (a, b)]
            c, w = fft_model.twiddle(2 * d)
            p = fx.wrap(fx.rshift(m[0] * c - m[1] * w, 16), 16)
            q = fx.wrap(fx.rshift(m[0] * w + m[1] * c, 16), 16)
            a, b = np.stack([s[0], p], 1).reshape(-1), np.stack([s[1], q], 1).reshape(-1)
            d //= 2
            stage += 1
        y = np.empty(n, dtype=complex)
        y[fft_model.bit_reverse(n)] = (a + 1j * b) / 32768 / 2**skip
        out[label] = r(20 * np.log10(np.maximum(np.abs(y), 1e-6)))
    save("fft-overflow", {
        "settings": "N 1024 · NO WINDOW · TONES AT BIN 100 (-6 dBFS) AND 333 (-41 dBFS)",
        "x": {"label": "Bin", "min": 0, "max": 1023},
        "y": {"label": "Level (dBFS)", "min": -125, "max": 5},
        "series": [{"name": k, "x0": 0, "dx": 1, "y": v} for k, v in out.items()],
    })


def main() -> None:
    truncation()
    overflow()
    fir_response()
    cic_wrap()
    polyphase_order()
    nco_spectra()
    floors()
    spectra_12bit()
    fft_overflow()


if __name__ == "__main__":
    main()
