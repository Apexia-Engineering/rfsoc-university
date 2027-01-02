#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 6: where the noise floor should be, and where a fixed-point FFT puts it.

    python3 floor.py                          the table in the lesson (about 20 seconds)
    python3 floor.py --expect 4096 --bits 12  the floor to expect for N points and a word length

The test signal is complex: a tone at -6 dBFS, a weak one at -90 dBFS, and noise of 18
steps RMS in I and in Q. That is about 10 effective bits, sitting in 16-bit words.
Levels are in dBFS, and 0 dBFS is a complex tone that just reaches full scale.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from scipy.signal import get_window

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fft_model as fm  # noqa: E402
import fx  # noqa: E402

NOISE = 18.0     # steps RMS in each of I and Q
WEAK_DBFS = -90.0
GUARD = 6        # bins to leave out on each side of a tone


def enbw_db(window: str, n: int = 4096) -> float:
    """Noise bandwidth of a window in bins, in dB: 1.76 for Hann, 0 for none."""
    w = get_window(window, n)
    return float(10 * np.log10(n * np.sum(w**2) / np.sum(w) ** 2))


def expected_floor(n: int, snr_db: float, is_complex: bool, window: str = "hann") -> float:
    """Mean floor per bin for noise that is snr_db below a full-scale tone."""
    bins = n if is_complex else n / 2
    return -snr_db - 10 * np.log10(bins) + enbw_db(window)


def measure(n: int, width: int = 16, halving: str = "half_even", product: str = "half_even", seed: int = 5) -> dict[str, float]:
    """Floor, weak-tone level and share of bins that are exactly zero, through the fixed-point FFT."""
    rng = np.random.default_rng(seed)
    frames = max(3, 32768 // n)
    w, t = get_window("hann", n), np.arange(n)
    strong, weak = int(0.1 * n), int(0.3 * n)
    extra = 2 ** (width - 16)
    total = np.zeros(n)
    for _ in range(frames):
        z = 0.5 * 32767 * np.exp(2j * np.pi * strong * t / n) + 32767 * 10 ** (WEAK_DBFS / 20) * np.exp(2j * np.pi * weak * t / n)
        z = np.rint(z + rng.normal(0, NOISE, n) + 1j * rng.normal(0, NOISE, n))
        re, im = np.rint(z.real * w * extra).astype(np.int64), np.rint(z.imag * w * extra).astype(np.int64)
        re, im = fm.fft_fixed(re, im, width, halving, product)
        y = np.empty(n, dtype=complex)
        y[fm.bit_reverse(n)] = re + 1j * im
        total += np.abs(y / (32768 * extra) / np.mean(w)) ** 2
    p = total / frames
    rest = np.ones(n, dtype=bool)
    for k in (strong, weak):
        rest[k - GUARD : k + GUARD + 1] = False
    db = lambda v: float(10 * np.log10(v)) if v > 0 else float("-inf")  # noqa: E731
    return {"floor": db(p[rest].mean()), "weak": db(p[weak]), "zeros": float(np.mean(p[rest] == 0))}


def input_floor(n: int) -> float:
    """What the test signal's own noise (and its rounding to steps) gives."""
    return expected_floor(n, -10 * np.log10(2 * (NOISE**2 + 1 / 12) / 32768**2), True)


CASES = [("16 bits, rounds to even", 16, "half_even", "half_even"), ("16 bits, truncates", 16, "trunc", "half_up"),
         ("20 bits, rounds to even", 20, "half_even", "half_even"), ("24 bits, rounds to even", 24, "half_even", "half_even")]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--expect", type=int, metavar="N")
    ap.add_argument("--bits", type=float, default=12)
    a = ap.parse_args()
    if a.expect:
        for kind, c in (("real", False), ("complex", True)):
            print(f"{kind:8s} N = {a.expect}, {a.bits:g} bits, Hann: {expected_floor(a.expect, fx.ideal_snr_db(a.bits), c):.1f} dBFS per bin")
        return
    lengths = (256, 1024, 4096, 16384)
    show = lambda v: f"{v:8.1f}" if np.isfinite(v) else "    none"  # noqa: E731
    print("noise floor, dBFS per bin  " + "".join(f"{n:8d}" for n in lengths))
    print(f"{'the input itself':27s}" + "".join(show(input_floor(n)) for n in lengths))
    weak = {}
    for name, width, halving, product in CASES:
        got = [measure(n, width, halving, product) for n in lengths]
        weak[name] = got
        print(f"{name:27s}" + "".join(show(g["floor"]) for g in got), flush=True)
    print(f"\nthe tone at {WEAK_DBFS:g} dBFS reads")
    for name, got in weak.items():
        print(f"{name:27s}" + "".join(show(g["weak"]) for g in got))


if __name__ == "__main__":
    main()
