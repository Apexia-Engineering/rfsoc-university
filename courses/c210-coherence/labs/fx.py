# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""fx: the few fixed-point operations the 210 models share with their HDL.

Values are plain integers in NumPy int64 arrays. The format lives in the comments: Q2.16 means
18 bits with 16 after the point, so 65536 stands for 1.0. F4 module 1 explains the idea in full.
"""
from __future__ import annotations

import numpy as np


def limits(width: int) -> tuple[int, int]:
    """Smallest and largest value of a signed width-bit integer."""
    return -(1 << (width - 1)), (1 << (width - 1)) - 1


def sat(n, width: int):
    """Clamp to the ends of the range, as a good output stage does."""
    lo, hi = limits(width)
    return np.clip(np.asarray(n, dtype=np.int64), lo, hi)


def round_shift(n, bits: int):
    """Divide by 2**bits and round: add half an output step, then cut. An exact half goes up."""
    n = np.asarray(n, dtype=np.int64)
    return n if bits == 0 else (n + (1 << (bits - 1))) >> bits


def to_fix(x, width: int, frac: int):
    """Real numbers to signed integers with `frac` fraction bits, rounded and clamped."""
    return sat(np.rint(np.asarray(x, dtype=np.float64) * 2.0**frac), width)
