# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The golden model: the filter in integers, doing exactly what the hardware will do.

Your turn. This version runs and looks right on a quiet sine, and it is wrong in
three places. Replace each body so that the model does integer arithmetic only:

  1. accumulate: the exact sum of products, in a type that cannot wrap.
  2. round_shift: divide by 2**shift, rounding to nearest with halves going up.
     Hardware does this by adding half and shifting right. No floats.
  3. saturate: clamp to the range of a signed number of `bits` bits.

Then run `make test`.
"""
from __future__ import annotations

import numpy as np


def accumulate(x: np.ndarray, h: np.ndarray) -> np.ndarray:
    """The exact sum of products for every output sample, before any rounding."""
    return np.convolve(x, h)[: len(x)]                    # TODO: which type is this sum in?


def round_shift(acc: np.ndarray, shift: int) -> np.ndarray:
    """Divide by 2**shift, rounding to nearest, halves up."""
    return np.round(acc / 2**shift)                       # TODO: integers only


def saturate(v: np.ndarray, bits: int) -> np.ndarray:
    """Clamp to the range of a signed number of this many bits."""
    return v.astype(np.int16)                             # TODO: this wraps


def fir_golden(x: np.ndarray, h: np.ndarray, shift: int = 17, y_bits: int = 16) -> np.ndarray:
    return saturate(round_shift(accumulate(x, h), shift), y_bits)
