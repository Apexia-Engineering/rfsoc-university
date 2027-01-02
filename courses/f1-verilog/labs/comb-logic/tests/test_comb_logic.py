# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F1 module 3: lead_one8 on all 256 inputs, and level_bar in every order that exposes a latch."""
from __future__ import annotations

import random
from pathlib import Path

import cocotb
import pytest

import f1lab
from f1lab import settle, uint

LAB = Path(__file__).resolve().parent.parent


@cocotb.test()
async def highest_bit_wins(dut):
    """Every input there is. bit_length() is Python's way to find the highest set bit."""
    for x in range(256):
        await settle(dut, x=x)
        want = max(x.bit_length() - 1, 0)
        assert uint(dut.found) == (x != 0), f"x={x:08b}: found={uint(dut.found)}"
        assert uint(dut.pos) == want, f"x={x:08b}: pos={uint(dut.pos)}, expected {want}"


@cocotb.test()
async def level_by_level(dut):
    """All 16 levels, rising, with the meter on."""
    for level in range(16):
        await settle(dut, on=1, over=0, level=level)
        want = (1 << min(level, 7)) - 1
        assert uint(dut.bar) == want, f"level={level}: bar={uint(dut.bar):08b}, expected {want:08b}"


@cocotb.test()
async def no_memory(dut):
    """Combinational logic has no past: the same inputs must give the same output in any order."""
    rng = random.Random(3)
    last = "nothing"
    for _ in range(500):
        on, level, over = rng.randrange(2), rng.randrange(16), rng.randrange(2)
        await settle(dut, on=on, level=level, over=over)
        want = on * (over << 7 | (1 << min(level, 7)) - 1)
        now = f"on={on} level={level} over={over}"
        assert uint(dut.bar) == want, f"{now}, coming from {last}: bar={uint(dut.bar):08b}, expected {want:08b}"
        last = now


def test_lead_one8() -> None:
    f1lab.run(LAB, ["lead_one8.sv"], "lead_one8", "test_comb_logic", testcase="highest_bit_wins")


def test_level_bar() -> None:
    f1lab.run(LAB, ["level_bar.sv"], "level_bar", "test_comb_logic", testcase=["level_by_level", "no_memory"])


@pytest.mark.parametrize("module", ["lead_one8", "level_bar"])
def test_no_latch_warning(module: str) -> None:
    """Verilator must have nothing to say about either file."""
    said = f1lab.lint([f1lab.source(LAB, f"{module}.sv")], module)
    assert not said, said
