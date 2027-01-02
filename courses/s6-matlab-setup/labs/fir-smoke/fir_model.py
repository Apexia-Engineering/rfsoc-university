#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The bit-true model of the smoke-test FIR. MATLAB and the HDL must return these integers.

    x        16-bit signed, 15 fraction bits      sfix16_En15   Q1.15
    h        16 coefficients, same format         sfix16_En15
    sum      36-bit signed, 30 fraction bits      sfix36_En30   nothing is lost here
    y        16-bit signed, 15 fraction bits, rounded half to even, then saturated

    python3 fir_model.py --write vectors      the input and the expected output, one integer a line
    python3 fir_model.py --matlab             the coefficients, ready to paste into fir_coeffs.m
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

# scipy.signal.firwin(16, 0.3), scaled by 2^15 and rounded. A low-pass: unity gain at DC.
H = np.array([78, -30, -390, -817, -273, 2259, 6231, 9325,
              9325, 6231, 2259, -273, -817, -390, -30, 78], dtype=np.int64)
TAPS = len(H)


def round_even_shift(v: np.ndarray, shift: int) -> np.ndarray:
    """v / 2^shift, to the nearest integer, and to the even one when v is exactly halfway.
    MATLAB calls this rounding method Convergent."""
    v = np.asarray(v, dtype=np.int64)
    floor = v >> shift
    rest = v - (floor << shift)
    half = 1 << (shift - 1)
    return floor + ((rest > half) | ((rest == half) & (floor & 1 == 1)))


def saturate(v: np.ndarray, bits: int = 16) -> np.ndarray:
    return np.clip(v, -(1 << (bits - 1)), (1 << (bits - 1)) - 1)


def fir(x: np.ndarray) -> np.ndarray:
    """One output for every input, in order. The filter starts full of zeros."""
    acc = np.convolve(np.asarray(x, dtype=np.int64), H)[:len(x)]
    assert np.all(np.abs(acc) < 1 << 35), "36 bits are not enough"
    return saturate(round_even_shift(acc, 15))


def stimulus() -> np.ndarray:
    """Two impulses, steps to both ends of the range, the input that hurts this filter most, a tone
    and noise. 641 samples. Each part has a job, and the lesson says which."""
    rng = np.random.default_rng(6)
    top, bottom = 32767, -32768
    worst = np.where(H[::-1] >= 0, top, bottom)          # every product has the same sign
    n = np.arange(200)
    parts = [
        [top], np.zeros(TAPS),                            # the coefficients come out one by one
        [1 << 14], np.zeros(TAPS),                        # half of each: odd ones land exactly halfway
        np.full(24, top), np.full(24, bottom), np.zeros(TAPS),
        worst, -1 - worst, np.zeros(TAPS),                # the largest positive and negative sums
        np.round(0.9 * top * np.sin(2 * np.pi * 0.05 * n)),
        rng.integers(bottom, top + 1, 295),
    ]
    return np.concatenate([np.asarray(p, dtype=np.int64) for p in parts])


def write(folder: Path) -> None:
    folder.mkdir(exist_ok=True)
    x = stimulus()
    np.savetxt(folder / "x.txt", x, fmt="%d")
    np.savetxt(folder / "y_expected.txt", fir(x), fmt="%d")
    print(f"{len(x)} samples in {folder}/x.txt and {folder}/y_expected.txt")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--write", type=Path, metavar="FOLDER")
    ap.add_argument("--matlab", action="store_true")
    args = ap.parse_args(argv)
    if args.matlab:
        print("h = [" + " ".join(str(v) for v in H) + "] / 2^15;")
    elif args.write:
        write(args.write)
    else:
        x = stimulus()
        y = fir(x)
        print(f"{TAPS} taps, DC gain {H.sum() / 2**15:.5f}, sum of |h| {np.abs(H).sum() / 2**15:.5f}")
        print(f"{len(x)} samples in, {int(np.sum((y == 32767) | (y == -32768)))} outputs at the limit of 16 bits")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
