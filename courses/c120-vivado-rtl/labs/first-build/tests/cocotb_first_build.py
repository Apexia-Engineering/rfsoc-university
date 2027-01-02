# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The heartbeat, with a 6-bit counter so that it beats within the simulation."""
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, RisingEdge


@cocotb.test()
async def beats_at_the_right_rate(dut):
    dut.resetn.value = 0
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    await ClockCycles(dut.clk, 3)
    await FallingEdge(dut.clk)
    assert str(dut.led.value) == "1000", "in reset only led(3) is on"
    dut.resetn.value = 1
    seen = []
    for _ in range(128):
        await RisingEdge(dut.clk)
        await FallingEdge(dut.clk)
        seen.append(int(dut.led.value))
    # The counter reads k + 1 after edge k. Bit 5 is led(0), bit 4 is led(1).
    for k, led in enumerate(seen):
        n = (k + 1) % 64
        assert led == 0b1100 | (n >> 4 & 1) << 1 | n >> 5, f"clock {k}: led = {led:04b}"


@cocotb.test()
async def no_clock_no_beat(dut):
    """Without the processor's clock, led(3) is on and nothing else ever changes."""
    await cocotb.triggers.Timer(1, unit="ns")
    before = str(dut.led.value)
    dut.resetn.value = 1
    await cocotb.triggers.Timer(5, unit="us")
    assert str(dut.led.value)[0] == "1"
    assert str(dut.led.value)[2:] == before[2:], "a counter moved without a clock"
