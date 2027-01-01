#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The golden model of the parallel front end: one sample at a time, integers only.

    python3 ssr_model.py                 mix a 1500 MHz tone to 20 MHz and filter it
    python3 ssr_model.py --stale-lane 3  the same, with one lane's FIR reading old samples
    python3 ssr_model.py --write-mem     rebuild mem/sine.mem and mem/coefs.mem

There is no `L` in the arithmetic. The RTL must give these numbers at every L.
Simulated data. 230 module 1.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
FS = 4915.2                     # MSPS, real samples from one RF-ADC
TABLE_BITS = 10                 # 1024 points for a whole cycle
TAPS = 32


def sine_table() -> np.ndarray:
    n = np.arange(1 << TABLE_BITS)
    return np.round(32767 * np.sin(2 * np.pi * n / len(n))).astype(np.int64)


def coefficients() -> np.ndarray:
    """32-tap symmetric low pass, cutoff near 0.1 fs, Q1.15, unity gain at DC."""
    n = np.arange(TAPS) - (TAPS - 1) / 2
    h = 0.2 * np.sinc(0.2 * n) * np.kaiser(TAPS, 7.0)
    return np.round(h / h.sum() * 32768).astype(np.int64)


def round_shift(v, bits: int):
    return (np.asarray(v, dtype=np.int64) + (1 << (bits - 1))) >> bits


def sat16(v):
    return np.clip(v, -32768, 32767)


def phase(n: int, inc: int) -> np.ndarray:
    """Phase of samples 0 to n-1, 32 bits, wrapping."""
    return (np.arange(n, dtype=np.int64) * inc) % (1 << 32)


def nco(n: int, inc: int) -> tuple[np.ndarray, np.ndarray]:
    table = sine_table()
    a = phase(n, inc) >> (32 - TABLE_BITS)
    return table[(a + len(table) // 4) % len(table)], table[a]           # cos, sin


def mix(x: np.ndarray, inc: int) -> tuple[np.ndarray, np.ndarray]:
    """x times exp(-j phase): moves the NCO frequency to zero."""
    c, s = nco(len(x), inc)
    return sat16(round_shift(x * c, 15)), sat16(round_shift(-x * s, 15))


def fir(x: np.ndarray, h: np.ndarray | None = None) -> np.ndarray:
    h = coefficients() if h is None else h
    return sat16(round_shift(np.convolve(x, h)[: len(x)], 15))


def fir_stale(x: np.ndarray, lanes: int, lane: int) -> np.ndarray:
    """The classic alignment bug: one lane's filter reads samples one word too old."""
    y = fir(x)
    late = fir(np.concatenate([np.zeros(lanes, np.int64), x]))[: len(x)]
    y[lane::lanes] = late[lane::lanes]
    return y


def freq_to_inc(mhz: float, fs: float = FS) -> int:
    return round(mhz / fs * 2**32) % 2**32


def spectrum(z: np.ndarray, fs: float = FS) -> tuple[np.ndarray, np.ndarray]:
    n = len(z)
    k = np.arange(n)
    a = (0.35875, 0.48829, 0.14128, 0.01168)
    w = sum((-1) ** i * c * np.cos(2 * np.pi * i * k / n) for i, c in enumerate(a))
    s = np.fft.fftshift(np.fft.fft(z * w)) / w.sum() / 32768
    return np.fft.fftshift(np.fft.fftfreq(n, 1 / fs)), 20 * np.log10(np.abs(s) + 1e-12)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write-mem", action="store_true")
    ap.add_argument("--stale-lane", type=int, metavar="K")
    ap.add_argument("--lanes", type=int, default=8)
    a = ap.parse_args()
    if a.write_mem:
        (HERE / "mem").mkdir(exist_ok=True)
        for name, v in (("sine", sine_table()), ("coefs", coefficients())):
            (HERE / "mem" / f"{name}.mem").write_text("".join(f"{int(x) & 0xFFFF:04x}\n" for x in v))
        print("wrote mem/sine.mem and mem/coefs.mem")
        return
    n = 1 << 14
    tone = round(1500 * n / FS) * FS / n                       # on a bin, so the line is clean
    rng = np.random.default_rng(230)
    x = np.round(16384 * np.cos(2 * np.pi * tone / FS * np.arange(n)) + rng.normal(0, 20, n)).astype(np.int64)
    i, q = mix(x, freq_to_inc(1480))
    f = (lambda v: fir_stale(v, a.lanes, a.stale_lane)) if a.stale_lane is not None else fir
    fr, s = spectrum(f(i) + 1j * f(q))
    print(f"{tone:.1f} MHz real tone at -6 dBFS, NCO 1480 MHz, {TAPS}-tap low pass"
          + (f", lane {a.stale_lane} of {a.lanes} one word late" if a.stale_lane is not None else ""))
    for _ in range(8):
        k = int(np.argmax(s))
        if s[k] < -85:
            break
        print(f"  {fr[k]:+9.1f} MHz  {s[k]:7.1f} dBFS")
        s[max(k - 6, 0): k + 7] = -200
    if a.stale_lane is None:
        print("  nothing else above -85 dBFS")


if __name__ == "__main__":
    main()
