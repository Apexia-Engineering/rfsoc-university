# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F2 module 15: fx_mul against an exact Python model of round-and-saturate."""
from __future__ import annotations

import random
from fractions import Fraction
from pathlib import Path

import cocotb
from cocotb.triggers import Timer

import f2lab

LAB = Path(__file__).resolve().parent.parent
ONE = 1 << 15  # Q1.15: the integer 32768 means 1.0


def s16(x: int) -> int:
    return x - (1 << 16) if x & 0x8000 else x


def model(a: int, b: int) -> int:
    """Q1.15 product of two Q1.15 codes: nearest code, ties to even, clamped."""
    exact = Fraction(s16(a) * s16(b), ONE)  # the product in units of 2**-15
    q = round(exact)  # Python's round() sends exact ties to the even neighbor
    return max(-ONE, min(ONE - 1, q))


@cocotb.test()
async def multiplies(dut):
    """Corners, exact ties and 3,000 random pairs."""
    rng = random.Random(15)
    codes = [0x0000, 0x0001, 0x7FFF, 0x8000, 0x8001, 0xFFFF, 0x4000, 0xC000, 0x2000]
    pairs = [(a, b) for a in codes for b in codes]
    pairs += [(0x0001, 0x4000), (0x0003, 0x4000), (0xFFFF, 0x4000), (0xFFFD, 0x4000)]  # products of exactly n + 1/2 LSB
    pairs += [(rng.randrange(1 << 16), rng.randrange(1 << 16)) for _ in range(3000)]
    for a, b in pairs:
        dut.a.value, dut.b.value = a, b
        await Timer(1, unit="ns")
        got, want = s16(int(dut.y.value)), model(a, b)
        assert got == want, (
            f"{s16(a) / ONE:+.6f} * {s16(b) / ONE:+.6f}: y={got} ({got / ONE:+.6f}), expected {want} ({want / ONE:+.6f})"
        )


def test_fx_mul() -> None:
    f2lab.run(LAB, ["fx_mul.vhd"], "fx_mul", "test_fx_mul")
