# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F2 module 12: popcount16 on every 16-bit word; delay_line at three depths."""
from __future__ import annotations

import random
from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge, Timer

import f2lab

LAB = Path(__file__).resolve().parent.parent


@cocotb.test()
async def counts_every_word(dut):
    """All 65,536 words."""
    for word in range(1 << 16):
        dut.bits.value = word
        await Timer(1, unit="ns")
        assert int(dut.count.value) == bin(word).count("1"), f"bits={word:016b}: count={int(dut.count.value)}"


@cocotb.test()
async def delays_by_stages(dut):
    """dout repeats din exactly STAGES clocks later."""
    stages = int(cocotb.top.STAGES.value)
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    rng = random.Random(stages)
    history: list[int] = []
    await FallingEdge(dut.clk)
    for k in range(200):
        bit = rng.randrange(2)
        dut.din.value = bit
        history.append(bit)
        await RisingEdge(dut.clk)
        await ReadOnly()
        if k >= stages:
            # after edge k, dout holds the din that was sampled at edge k - STAGES + 1
            assert int(dut.dout.value) == history[k - stages + 1], f"STAGES={stages}, cycle {k}"
        await FallingEdge(dut.clk)


def test_popcount16() -> None:
    f2lab.run(LAB, ["popcount16.vhd"], "popcount16", "test_loops", tag="popcount16", testcase="counts_every_word")


@pytest.mark.parametrize("stages", [1, 3, 8])
def test_delay_line(stages: int) -> None:
    f2lab.run(
        LAB, ["delay_line.vhd"], "delay_line", "test_loops",
        parameters={"STAGES": stages}, tag=f"delay_line_{stages}", testcase="delays_by_stages",
    )
