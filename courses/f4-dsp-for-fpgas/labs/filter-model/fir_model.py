# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 8: the bit-true model of rtl/fir_sym, vectorized. You write fir()."""
from __future__ import annotations

import numpy as np


def fir(x: np.ndarray, h: np.ndarray, shift: int, out_width: int) -> np.ndarray:
    """Output n is the sum of h[k] x[n-k], rounded half up by `shift` bits and saturated.

    x and h are integers. One output for every input, with zeros before the first input.
    """
    # This is the floating-point filter most people write first. It is close, and close fails.
    # TODO: make it bit-true. Stay in int64 from start to end: no float, no np.round.
    y = np.convolve(x / 2**15, h / 2**shift)[: len(x)]
    return np.round(y * 2**15).astype(np.int16)
