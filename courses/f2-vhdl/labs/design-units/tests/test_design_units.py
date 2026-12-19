# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F2 module 3: majority3 on all eight inputs, compare8 on a sweep of pairs."""
from __future__ import annotations

import random
from pathlib import Path

import cocotb
from cocotb.triggers import Timer

import f2lab

LAB = Path(__file__).resolve().parent.parent


@cocotb.test()
async def majority_truth_table(dut):
    """y is 1 when two or more inputs are 1."""
    for v in range(8):
        a, b, c = (v >> 2) & 1, (v >> 1) & 1, v & 1
        dut.a.value, dut.b.value, dut.c.value = a, b, c
        await Timer(1, unit="ns")
        expected = 1 if a + b + c >= 2 else 0
        assert int(dut.y.value) == expected, f"a={a} b={b} c={c}: y={dut.y.value}, expected {expected}"


@cocotb.test()
async def compare_pairs(dut):
    """gt and eq agree with Python on edge cases and 500 random pairs."""
    rng = random.Random(3)
    pairs = [(0, 0), (255, 255), (255, 0), (0, 255), (128, 127), (127, 128)]
    pairs += [(rng.randrange(256), rng.randrange(256)) for _ in range(500)]
    for a, b in pairs:
        dut.a.value, dut.b.value = a, b
        await Timer(1, unit="ns")
        assert int(dut.gt.value) == (a > b), f"{a} > {b}: gt={dut.gt.value}"
        assert int(dut.eq.value) == (a == b), f"{a} = {b}: eq={dut.eq.value}"


def test_majority3() -> None:
    f2lab.run(LAB, ["majority3.vhd"], "majority3", "test_design_units", tag="majority3", testcase="majority_truth_table")


def test_compare8() -> None:
    f2lab.run(LAB, ["compare8.vhd"], "compare8", "test_design_units", tag="compare8", testcase="compare_pairs")
