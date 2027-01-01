# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Word lengths for the 31-tap filter, and a function that names an error from its shape.

Your turn.

  1. FORMATS below is what a first C port often ends up with. Use the tables from
     `python3 fixed.py ranges`, `sweep` and `level` to fix it. The specification:
       - at least 80 dB between the output and its error on the normal scene
       - the stopband stays below -50 dB
       - nothing wraps, whatever the input does
       - taps of at most 18 bits, so that one DSP slice does one product
       - no more than 40 bits in the sum: this adder tree is built in logic
       - no wasted tap bits: the largest tap uses the top of its range

  2. diagnose: given an output and what it should have been, both in LSBs, return
     "rounding", "truncation", "saturation", "overflow" or "timing". Start from
     `python3 fixed.py errors`: what is the mean? How large are the large ones?
"""
from __future__ import annotations

import numpy as np

from fixed import Formats

FORMATS = Formats(
    h_bits=12,
    h_frac=11,
    acc_bits=32,
    y_bits=12,
    y_frac=11,
    rounding="floor",
    overflow="wrap",
)                                                         # TODO: change these until `make test` passes


def diagnose(got: np.ndarray, want: np.ndarray, limit: int = 2**15) -> str:
    """Name the cause of the difference between two outputs, both in LSBs."""
    return "rounding"                                     # TODO
