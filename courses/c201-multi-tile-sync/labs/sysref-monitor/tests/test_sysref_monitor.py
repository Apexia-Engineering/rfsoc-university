# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""201 module 2: a SYSREF monitor that reports the period, a lock and a count of bad periods."""
from __future__ import annotations

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

import c201lab

EXPECT, GOOD = 100, 4


async def start(dut):
    cocotb.start_soon(Clock(dut.clk, 2, unit="ns").start())
    dut.rst.value = 1
    dut.sysref_rise.value = 0
    for _ in range(3):
        await FallingEdge(dut.clk)
    dut.rst.value = 0


async def edges(dut, gaps):
    """One SYSREF edge, then one more after each gap (in clocks)."""
    for gap in [1, *gaps]:
        for _ in range(gap - 1):
            await FallingEdge(dut.clk)
        dut.sysref_rise.value = 1
        await FallingEdge(dut.clk)
        dut.sysref_rise.value = 0


def state(dut):
    return int(dut.period.value), int(dut.locked.value), int(dut.errors.value)


@cocotb.test()
async def locks_after_enough_good_periods(dut):
    await start(dut)
    await edges(dut, [EXPECT] * (GOOD - 1))
    assert state(dut) == (EXPECT, 0, 0), "not yet: one good period short"
    await edges_more(dut, [EXPECT])
    assert state(dut) == (EXPECT, 1, 0)


async def edges_more(dut, gaps):
    for gap in gaps:
        for _ in range(gap - 1):
            await FallingEdge(dut.clk)
        dut.sysref_rise.value = 1
        await FallingEdge(dut.clk)
        dut.sysref_rise.value = 0


@cocotb.test()
async def one_clock_of_flicker_counts_twice(dut):
    """An edge caught one clock late makes a period of 101 and then one of 99."""
    await start(dut)
    await edges(dut, [EXPECT] * 6)
    assert state(dut) == (EXPECT, 1, 0)
    await edges_more(dut, [EXPECT + 1])
    assert state(dut) == (EXPECT + 1, 0, 1)
    await edges_more(dut, [EXPECT - 1])
    assert state(dut) == (EXPECT - 1, 0, 2)
    await edges_more(dut, [EXPECT] * GOOD)
    assert state(dut) == (EXPECT, 1, 2), "locks again, and remembers the errors"


@cocotb.test()
async def drops_lock_when_sysref_stops(dut):
    await start(dut)
    await edges(dut, [EXPECT] * 5)
    assert state(dut)[1] == 1
    for _ in range(2 * EXPECT + 5):
        await FallingEdge(dut.clk)
    assert state(dut) == (EXPECT, 0, 0), "a stopped SYSREF drops the lock and is not a bad period"
    await edges_more(dut, [50, EXPECT, EXPECT])
    assert state(dut) == (EXPECT, 0, 0), "the gap itself must not count as an error"


@pytest.mark.parametrize("hdl", c201lab.hdls())
def test_sysref_monitor(hdl):
    c201lab.run(__file__, hdl, ["sysref_monitor"], "sysref_monitor", "test_sysref_monitor",
                parameters={"EXPECT": EXPECT, "GOOD": GOOD})
