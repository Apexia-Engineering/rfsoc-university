# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The golden model: the filter in integers, doing exactly what the hardware will do.

Reference answer for F8 module 2.
"""
from __future__ import annotations

import numpy as np


def accumulate(x: np.ndarray, h: np.ndarray) -> np.ndarray:
    """The exact sum of products for every output sample, before any rounding."""
    x = np.asarray(x, dtype=np.int64)
    h = np.asarray(h, dtype=np.int64)
    return np.convolve(x, h)[: len(x)]


def round_shift(acc: np.ndarray, shift: int) -> np.ndarray:
    """Divide by 2**shift, rounding to nearest, halves up: add half, then shift right."""
    return (acc + (1 << (shift - 1))) >> shift


def saturate(v: np.ndarray, bits: int) -> np.ndarray:
    """Clamp to the range of a signed number of this many bits."""
    return np.clip(v, -(1 << (bits - 1)), (1 << (bits - 1)) - 1)


def fir_golden(x: np.ndarray, h: np.ndarray, shift: int = 17, y_bits: int = 16) -> np.ndarray:
    return saturate(round_shift(accumulate(x, h), shift), y_bits)
