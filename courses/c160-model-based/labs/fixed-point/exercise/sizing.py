# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Size the types of an FIR from its coefficients. Fill in the three functions.

`Fmt(bits, frac)` is a signed format; see ../fxp.py. All three answers must hold for every
input the sample format can carry, not for a typical one.
"""
from fxp import Fmt


def worst_case_gain(h) -> float:
    """The largest |output| a filter can give for inputs that never pass 1.0."""
    return abs(sum(h))                            # wrong: this is the gain for a constant input


def integer_bits(peak: float) -> int:
    """How many bits a signed format needs left of the binary point, sign not counted, to hold
    every value from -peak to +peak. 0.99 needs 0, 1.0 needs 1 and 1.76 needs 1."""
    return 0                                      # wrong: enough for a tone


def accumulator(h_int, x: Fmt, h: Fmt) -> Fmt:
    """The smallest format that holds the exact sum of products for any input: no rounding, no
    overflow, no wasted bit. h_int are the coefficients as stored integers in format h."""
    return Fmt(x.bits + h.bits, x.frac + h.frac)  # wrong: room for one product, not for the sum
