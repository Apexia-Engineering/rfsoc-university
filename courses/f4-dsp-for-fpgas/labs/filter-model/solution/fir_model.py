# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 8: the bit-true model of rtl/fir_sym, vectorized."""
from __future__ import annotations

import numpy as np


def fir(x: np.ndarray, h: np.ndarray, shift: int, out_width: int) -> np.ndarray:
    """Output n is the sum of h[k] x[n-k], rounded half up by `shift` bits and saturated.

    x and h are integers. One output for every input, with zeros before the first input.
    """
    x = np.asarray(x, dtype=np.int64)
    acc = np.convolve(x, np.asarray(h, dtype=np.int64))[: len(x)]   # exact: integers in, integers out
    y = (acc + (1 << (shift - 1))) >> shift                         # >> on a signed integer is a floor
    return np.clip(y, -(1 << (out_width - 1)), (1 << (out_width - 1)) - 1)
