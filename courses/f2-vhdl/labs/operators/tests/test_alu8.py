# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F2 module 6: every ALU operation against a Python model."""
from __future__ import annotations

import random
from pathlib import Path

import cocotb
from cocotb.triggers import Timer

import f2lab

LAB = Path(__file__).resolve().parent.parent
NAMES = ["a + b", "a - b", "a and b", "a or b", "a xor b", "shift left", "signed shift right", "signed a < b"]


def signed8(x: int) -> int:
    return x - 256 if x & 0x80 else x


def model(op: int, a: int, b: int) -> int:
    if op == 0:
        return (a + b) & 0xFF
    if op == 1:
        return (a - b) & 0xFF
    if op == 2:
        return a & b
    if op == 3:
        return a | b
    if op == 4:
        return a ^ b
    if op == 5:
        return (a << 1) & 0xFF
    if op == 6:
        return (signed8(a) >> 1) & 0xFF  # Python's >> on a negative int copies the sign
    return 1 if signed8(a) < signed8(b) else 0


@cocotb.test()
async def every_operation(dut):
    """Corner values and 300 random pairs, for each of the eight op codes."""
    rng = random.Random(6)
    corners = [0x00, 0x01, 0x7F, 0x80, 0xFF, 0x55, 0xAA]
    pairs = [(a, b) for a in corners for b in corners]
    pairs += [(rng.randrange(256), rng.randrange(256)) for _ in range(300)]
    for op in range(8):
        for a, b in pairs:
            dut.a.value, dut.b.value, dut.op.value = a, b, op
            await Timer(1, unit="ns")
            got, want = int(dut.y.value), model(op, a, b)
            assert got == want, f"op={op:03b} ({NAMES[op]}) a=0x{a:02X} b=0x{b:02X}: y=0x{got:02X}, expected 0x{want:02X}"


def test_alu8() -> None:
    f2lab.run(LAB, ["alu8.vhd"], "alu8", "test_alu8")
