# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Fixed point with MATLAB's vocabulary: formats, four rounding methods, two overflow actions.

Numbers are Python or NumPy integers, the same "stored integers" a fi object holds, plus a Fmt
that says where the binary point is. fi(x, 1, 16, 15) in MATLAB is Fmt(16, 15) here.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Fmt:
    bits: int               # word length, sign included
    frac: int               # fraction length: the value is the integer / 2^frac
    signed: bool = True

    @property
    def lo(self) -> int:
        return -(1 << (self.bits - 1)) if self.signed else 0

    @property
    def hi(self) -> int:
        return (1 << (self.bits - self.signed)) - 1

    def __str__(self) -> str:
        return f"{'s' if self.signed else 'u'}fix{self.bits}_En{self.frac}"


def shift_round(v, shift: int, method: str = "Nearest") -> np.ndarray:
    """v / 2^shift as an integer. Methods as in MATLAB: Floor, Nearest (ties towards plus
    infinity), Convergent (ties to even) and Zero (towards zero)."""
    v = np.asarray(v, dtype=np.int64)
    if shift <= 0:
        return v << -shift
    floor, rest = v >> shift, v & ((1 << shift) - 1)
    half = 1 << (shift - 1)
    if method == "Floor":
        return floor
    if method == "Nearest":
        return floor + (rest >= half)
    if method == "Convergent":
        return floor + ((rest > half) | ((rest == half) & (floor & 1 == 1)))
    if method == "Zero":
        return floor + ((v < 0) & (rest != 0))
    raise ValueError(method)


def fit(v, fmt: Fmt, action: str = "Saturate") -> tuple[np.ndarray, int]:
    """Force integers into a format. Returns them and how many did not fit."""
    v = np.asarray(v, dtype=np.int64)
    over = (v < fmt.lo) | (v > fmt.hi)
    if action == "Saturate":
        out = np.clip(v, fmt.lo, fmt.hi)
    elif action == "Wrap":
        out = ((v - fmt.lo) & ((1 << fmt.bits) - 1)) + fmt.lo
    else:
        raise ValueError(action)
    return out, int(over.sum())


def to_fixed(x, fmt: Fmt, method: str = "Nearest", action: str = "Saturate") -> tuple[np.ndarray, int]:
    """Real numbers to stored integers: the constructor fi(x, s, w, f), with its default methods."""
    guard = 20                                   # exact for doubles well inside the range
    wide = np.rint(np.asarray(x, dtype=float) * 2.0 ** (fmt.frac + guard)).astype(np.int64)
    return fit(shift_round(wide, guard, method), fmt, action)


def to_real(v, fmt: Fmt) -> np.ndarray:
    return np.asarray(v, dtype=float) / 2.0 ** fmt.frac
