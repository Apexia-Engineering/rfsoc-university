#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Compare two files of integers, one per line, and say how they differ, not only that they do.

    python3 compare.py vectors/y_expected.txt build/y_rtl.txt
"""
from __future__ import annotations

import sys

import numpy as np


def explain(want: np.ndarray, got: np.ndarray, bits: int = 16) -> str:
    """One line on the kind of mismatch. The order matters: the cheapest explanation comes first."""
    n = min(len(want), len(got))
    if len(want) == len(got) and np.array_equal(want, got):
        return "identical"
    if n < 32:
        return f"only {n} samples to compare"
    a, b = want[:n].astype(np.int64), got[:n].astype(np.int64)
    for lag in (1, -1, 2, -2, 3, -3, 4, -4):
        x, y = (a[:n - lag], b[lag:]) if lag > 0 else (a[-lag:], b[:n + lag])
        if np.array_equal(x, y):
            return f"identical once shifted: got is {abs(lag)} sample(s) {'late' if lag > 0 else 'early'}"
    d = b - a
    if len(want) != len(got) and not d.any():
        return f"{len(want)} samples expected, {len(got)} found, and the ones present are identical"
    if np.all(np.abs(d) <= 1):
        return f"never more than 1 LSB apart, {np.count_nonzero(d)} of {n} samples: a rounding rule differs"
    span = 1 << bits
    wrapped = np.abs(np.abs(d) - span) < span // 4
    if wrapped.any() and np.all(np.abs(d[~wrapped]) <= 1):
        return f"{np.count_nonzero(wrapped)} samples jump by about 2^{bits}: wrap in one, saturation in the other"
    rail = span // 2 - 2                                                 # clipped samples say nothing
    free = (np.abs(a) < rail) & (np.abs(b) < rail)
    energy = float(np.dot(a[free], a[free]))
    gain = float(np.dot(a[free], b[free])) / energy if energy else 0.0
    if abs(gain) < 1:
        free = np.abs(a) < rail                                          # a smaller copy cannot clip
    if gain and free.sum() > n // 2 and np.all(np.abs(b - gain * a)[free] <= max(2.0, 2 * abs(gain))):
        return f"one is {gain:.4f} times the other: a binary point or a scale factor"
    return f"{np.count_nonzero(d)} of {n} samples differ, by up to {np.abs(d).max()}: not a delay, a scale or a rounding"


def load(path: str) -> np.ndarray:
    return np.loadtxt(path, dtype=np.int64, ndmin=1)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    want, got = load(argv[0]), load(argv[1])
    verdict = explain(want, got)
    ok = verdict == "identical"
    print(f"{'PASS' if ok else 'FAIL'}: {len(got)} samples, {verdict}")
    if not ok:
        n = min(len(want), len(got))
        bad = np.flatnonzero(want[:n] != got[:n])[:4]
        for k in bad:
            print(f"  sample {k}: expected {want[k]}, got {got[k]}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
