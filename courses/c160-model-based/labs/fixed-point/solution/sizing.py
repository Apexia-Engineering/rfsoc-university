# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Reference answer: size the types of an FIR from its coefficients."""
from fxp import Fmt


def worst_case_gain(h) -> float:
    """Pick every sample's sign to match its coefficient, and all the products add up."""
    return float(sum(abs(v) for v in h))


def integer_bits(peak: float) -> int:
    """The smallest i with peak < 2^i. At exactly 2^i the positive end does not fit."""
    i = 0
    while peak >= 2**i:
        i += 1
    return i


def accumulator(h_int, x: Fmt, h: Fmt) -> Fmt:
    """Every product has x.frac + h.frac fraction bits, so the sum does too. The widest sum comes
    from x at its most negative wherever h is negative, and so on: |sum| <= 2^(x.bits-1) * sum|h|."""
    peak = (1 << (x.bits - 1)) * sum(abs(int(v)) for v in h_int)
    return Fmt(peak.bit_length() + 1, x.frac + h.frac)
