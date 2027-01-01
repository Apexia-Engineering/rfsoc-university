# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The number formats of the filter, in one place. Module 3 shows where they come from.

Each value is an integer. Its real value is the integer divided by 2**frac.
"""
from __future__ import annotations

import numpy as np

from fir_float import design

X_BITS, X_FRAC = 16, 15    # input, -1 to just under +1
H_BITS, H_FRAC = 16, 17    # taps, -0.25 to just under +0.25: the largest tap is 0.24
ACC_BITS = 34              # holds the worst possible sum of products
Y_BITS, Y_FRAC = 16, 15    # output, the same format as the input
SHIFT = X_FRAC + H_FRAC - Y_FRAC  # 17: how far the sum moves right to become an output


def to_fixed(value, bits: int, frac: int) -> np.ndarray:
    """Real value to integer: scale, round to nearest, clamp to the range."""
    v = np.floor(np.asarray(value, dtype=np.float64) * 2.0**frac + 0.5)
    return np.clip(v, -(2 ** (bits - 1)), 2 ** (bits - 1) - 1).astype(np.int64)


def taps() -> np.ndarray:
    return to_fixed(design(), H_BITS, H_FRAC)
