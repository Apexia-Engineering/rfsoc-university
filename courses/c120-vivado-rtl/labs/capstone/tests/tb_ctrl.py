# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""rf_ctrl: registers out to the blocks, flags back, and arm as one clock."""
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge

from axil import Bus


@cocotb.test()
async def registers(dut):
    cocotb.start_soon(Clock(dut.aclk, 3256, unit="ps").start())
    for s in (dut.cap_busy, dut.cap_done, dut.cap_overflow, dut.cap_gap):
        s.value = 0
    bus = Bus(dut, dut.aclk)
    dut.aresetn.value = 0
    await ClockCycles(dut.aclk, 4)
    await FallingEdge(dut.aclk)
    dut.aresetn.value = 1
    assert await bus.read(0x00) == 0x52464354
    assert await bus.read(0x04) == 0 and int(dut.play.value) == 0
    for value in (1, 2, 4, 7, 0):
        await bus.write(0x04, value)
        assert (int(dut.play.value), int(dut.pick_b.value), int(dut.trig_en.value)) == (value & 1, value >> 1 & 1, value >> 2)
        assert await bus.read(0x04) == value
    await bus.write(0x08, 16127)
    await bus.write(0x0C, 0x123456)
    assert int(dut.play_last.value) == 16127 and int(dut.cap_beats.value) == 0x123456
    assert await bus.read(0x08) == 16127 and await bus.read(0x0C) == 0x123456
    pulses = 0

    async def count():
        nonlocal pulses
        while True:
            await FallingEdge(dut.aclk)
            pulses += int(dut.cap_arm.value)
    cocotb.start_soon(count())
    await bus.write(0x10, 1)
    await ClockCycles(dut.aclk, 5)
    assert pulses == 1, f"arm was high for {pulses} clocks"
    await bus.write(0x10, 0)
    await ClockCycles(dut.aclk, 5)
    assert pulses == 1 and await bus.read(0x10) == 0
    for bit, s in enumerate((dut.cap_busy, dut.cap_done, dut.cap_overflow, dut.cap_gap)):
        s.value = 1
        assert await bus.read(0x14) == 1 << bit
        s.value = 0
