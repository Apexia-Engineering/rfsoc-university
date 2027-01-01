# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""build_info over its bus: the constants, and a clock meter that is never more than a step out."""
from __future__ import annotations

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge

from axil import Bus

WINDOW = 1000                               # the test's millisecond is 10 us long


async def start(dut, adc_ps=None, dac_ps=None):
    dut.stamp.value, dut.adc_clk.value, dut.dac_clk.value = 0x5AC3_1234, 0, 0
    cocotb.start_soon(Clock(dut.aclk, 10, unit="ns").start())
    for clk, ps in ((dut.adc_clk, adc_ps), (dut.dac_clk, dac_ps)):
        if ps:
            cocotb.start_soon(Clock(clk, ps, unit="ps").start())
    bus = Bus(dut, dut.aclk)
    dut.aresetn.value = 0
    await ClockCycles(dut.aclk, 5)
    await FallingEdge(dut.aclk)
    dut.aresetn.value = 1
    return bus


@cocotb.test()
async def constants_and_scratch(dut):
    bus = await start(dut)
    assert await bus.read(0x00) == 0x424C4431
    assert await bus.read(0x04) == 0x1234ABCD
    assert await bus.read(0x08) == 1
    assert await bus.read(0x0C) == 0x5AC31234
    await bus.write(0x18, 0xCAFEF00D)
    await bus.write(0x04, 0)
    await bus.write(0x18, 0, strb=0b0111)
    assert await bus.read(0x18) == 0xCAFEF00D
    assert await bus.read(0x04) == 0x1234ABCD
    assert await bus.read(0x40) == 0


@cocotb.test()
async def measures_two_clocks(dut):
    """307.2 MHz on one input, 245.76 MHz on the other, each to one count in every window."""
    bus = await start(dut, adc_ps=3256, dac_ps=4070)
    await ClockCycles(dut.aclk, 2 * WINDOW + 20)
    for _ in range(5):
        await ClockCycles(dut.aclk, WINDOW)
        for addr, ps in ((0x10, 3256), (0x14, 4070)):
            got, want = await bus.read(addr), WINDOW * 10_000 / ps
            assert abs(got - want) <= 1.5, f"0x{addr:02X}: {got} edges, expected {want:.1f}"


@cocotb.test()
async def a_dead_clock_reads_zero(dut):
    bus = await start(dut, adc_ps=3256)
    await ClockCycles(dut.aclk, 3 * WINDOW)
    assert await bus.read(0x10) > 0
    assert await bus.read(0x14) == 0
