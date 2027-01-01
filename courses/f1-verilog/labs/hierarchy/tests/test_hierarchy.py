# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F1 module 2: moving_sum4 against NumPy's convolve, and its flip-flop count."""
from __future__ import annotations

from pathlib import Path

import cocotb
import numpy as np
import pytest

import f1lab
from f1lab import settle, start, tick, uint

LAB = Path(__file__).resolve().parent.parent
SOURCES = ["moving_sum4.sv", "delay_reg.sv", "adder.sv"]


async def compare(dut, x: np.ndarray) -> int:
    """Feed x, one sample per clock, and compare with the four-tap filter in NumPy."""
    want = np.convolve(x, [1, 1, 1, 1])[: len(x)]
    await start(dut, x=0)
    largest = 0
    for k in range(len(x)):
        await settle(dut, x=int(x[k]))
        got = uint(dut.y)
        assert got == want[k], f"sample {k}: y={got}, NumPy says {want[k]} (last four x: {x[max(0, k - 3):k + 1]})"
        largest = max(largest, got)
        await tick(dut)
    return largest


@cocotb.test()
async def one_pulse(dut):
    """A single 1 must come out four times: now, and in the next three clocks."""
    await compare(dut, np.array([1, 0, 0, 0, 0, 0, 0]))


@cocotb.test()
async def full_scale(dut):
    """Four samples of 255 make 1020, which needs all 10 bits of y."""
    largest = await compare(dut, np.full(6, 255))
    assert largest == 1020


@cocotb.test()
async def random_samples(dut):
    """2,000 random samples over the full 8-bit range."""
    largest = await compare(dut, np.random.default_rng(2).integers(0, 256, 2000))
    dut._log.info("largest y seen: %d", largest)


def test_moving_sum4() -> None:
    f1lab.run(LAB, SOURCES, "moving_sum4", "test_hierarchy")


def test_three_delays() -> None:
    """Three 8-bit delays: 24 flip-flops. The adders have none."""
    c = f1lab.cost([f1lab.source(LAB, s) for s in SOURCES], "moving_sum4")
    if c is None:
        pytest.skip("Yosys is not installed: pip install yowasp-yosys")
    assert c["ffs"] == 24 and c["latches"] == 0, f1lab.describe(c)
