# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The top level with a stand-in for the block design: is everything wired to the right thing?"""
import cocotb
from cocotb.triggers import Timer


@cocotb.test()
async def wiring(dut):
    dut.sw.value, dut.pb.value = 0x3, 0xA
    await Timer(499, unit="ns")  # the stand-in checks the status register at 480 ns
    assert str(dut.led.value) == "0101", "ctrl 0x0000FF05: LEDs 0 and 2, full brightness"
    await Timer(50, unit="ns")
    assert str(dut.led.value) == "0000", "ctrl 0x0000000F: all LEDs chosen, brightness 0"
