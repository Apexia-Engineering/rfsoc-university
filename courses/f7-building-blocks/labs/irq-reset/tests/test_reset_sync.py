# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F7 module 12: a reset that falls at once and rises on a clock edge."""
from __future__ import annotations

from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import ReadOnly, RisingEdge, Timer

import f7lab

LAB = Path(__file__).resolve().parent.parent


@cocotb.test()
async def falls_without_a_clock(dut):
    """The clock is not even running yet, and the reset must already work."""
    dut.clk.value = 0
    dut.arst_n.value = 1
    await Timer(1, unit="ns")
    dut.arst_n.value = 0
    await Timer(1, unit="ns")
    assert int(dut.rst_n.value) == 0


@cocotb.test()
async def rises_on_a_clock_edge(dut):
    dut.arst_n.value = 0
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    for phase in range(1, 10):  # release it at nine different moments within a clock
        dut.arst_n.value = 0
        await RisingEdge(dut.clk)
        await Timer(phase, unit="ns")
        dut.arst_n.value = 1
        edges = 0
        while True:
            await RisingEdge(dut.clk)
            edges += 1
            await ReadOnly()
            if int(dut.rst_n.value):
                break
            assert edges < 10
            await Timer(1, unit="ns")
        assert edges == 3, f"released {phase} ns after an edge: rst_n rose after {edges} edges, expected 3"
        await Timer(1, unit="ns")


@pytest.mark.parametrize("hdl", f7lab.languages())
def test_reset_sync(hdl: str) -> None:
    f7lab.run(LAB, hdl, ["reset_sync"], "reset_sync", "test_reset_sync")
