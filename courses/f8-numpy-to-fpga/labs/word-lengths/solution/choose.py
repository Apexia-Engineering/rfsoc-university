# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Word lengths for the 31-tap filter, and a function that names an error from its shape.

Reference answer for F8 module 3.
"""
from __future__ import annotations

import numpy as np

from fixed import Formats

FORMATS = Formats(
    h_bits=16,             # 14 would also reach 80 dB; a DSP slice takes up to 18, so 16 costs no more
    h_frac=17,             # the largest tap is 0.24, so two places more than 15 cost nothing
    acc_bits=34,           # sum(|h|) times the most negative input, and a sign
    y_bits=16,
    y_frac=15,
    rounding="nearest",
    overflow="saturate",
)


def diagnose(got: np.ndarray, want: np.ndarray, limit: int = 2**15) -> str:
    """Name the cause of the difference between two outputs, both in LSBs."""
    err = got - want
    big = np.abs(err) > 2
    if not big.any():
        return "truncation" if err.mean() < -0.25 else "rounding"
    if np.all(np.abs(want[big]) >= limit - 2) and np.all(np.abs(got[big]) >= limit - 2) and np.all(got[big] * want[big] > 0):
        return "saturation"                                  # only at the rails, and on the right side
    step = 2.0 ** np.round(np.log2(np.abs(err[big]).max()))  # wrapped values are off by a power of two
    on_step = np.abs(err[big] - step * np.round(err[big] / step)) < 2
    return "overflow" if on_step.mean() > 0.9 else "timing"
