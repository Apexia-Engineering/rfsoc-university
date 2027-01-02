# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F1 module 1: peak_hold against a Python model, and its flip-flop count."""
from __future__ import annotations

import random
from pathlib import Path

import cocotb
import pytest

import f1lab
from f1lab import settle, start, tick, uint

LAB = Path(__file__).resolve().parent.parent


@cocotb.test()
async def follows_the_model(dut):
    """3,000 random samples. Small ones at first, so the peak climbs in many steps."""
    rng = random.Random(1)
    await start(dut, x=0)
    assert uint(dut.peak) == 0, "after reset, peak should be 0"
    peak = 0
    for k in range(3000):
        x = rng.randrange(1 + min(255, k // 10))
        await settle(dut, x=x)
        assert uint(dut.bigger) == (x > peak), f"sample {k}: x={x}, peak so far {peak}, bigger={uint(dut.bigger)}"
        assert uint(dut.peak) == peak, f"sample {k}: peak moved before the clock edge"
        await tick(dut)
        peak = max(peak, x)
        assert uint(dut.peak) == peak, f"sample {k}: after x={x} peak={uint(dut.peak)}, expected {peak}"


@cocotb.test()
async def reset_wins(dut):
    """Reset clears the peak even while a big sample is on the input."""
    await start(dut, x=0)
    await tick(dut, x=200)
    assert uint(dut.peak) == 200
    await tick(dut, x=250, rst=1)
    assert uint(dut.peak) == 0, "with rst high, peak must go to 0 whatever x is"
    await tick(dut, x=7, rst=0)
    assert uint(dut.peak) == 7


def test_peak_hold() -> None:
    f1lab.run(LAB, ["peak_hold.sv"], "peak_hold", "test_first_circuit")


def test_eight_flip_flops() -> None:
    """One flip-flop per bit that has to be remembered: 8, no more and no fewer."""
    c = f1lab.cost([f1lab.source(LAB, "peak_hold.sv")], "peak_hold")
    if c is None:
        pytest.skip("Yosys is not installed: pip install yowasp-yosys")
    assert c["ffs"] == 8 and c["latches"] == 0, f1lab.describe(c)


def test_line_order_does_not_matter() -> None:
    """tb_order.sv holds one circuit written in two orders. Icarus and Verilator both agree."""
    f1lab.sim(LAB, ["../first-circuit/tb/tb_order.sv"], "tb_order")
