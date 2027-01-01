# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F3 capstone, part 2: verify axis_fir against a model in NumPy. Yours to write.

Write the plan first, as you did for the FIFO, from the six lines at the top of rtl/axis_fir.sv.

    1. Write model(): exact integers, the rounding and the clip of the specification. np.convolve
       does the sum.
    2. Send samples and compare every output and every tlast, bit for bit.
    3. Work out the eight samples that give the largest possible sum. Does your random test ever
       get near it?
    4. Then gaps, stalls, packets, a reset in the middle, and the speed.
"""
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles

from axis import AxisBus, AxisMonitor, AxisSink, AxisSource, wait_beats


@cocotb.test(timeout_time=1, timeout_unit="ms")
async def constant_input(dut):
    """A constant comes out as the same constant once the filter has filled up: the taps add up to 1."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    source = AxisSource(AxisBus(dut, "s"), dut.clk)
    AxisSink(AxisBus(dut, "m"), dut.clk)
    dut.rst.value = 1
    await ClockCycles(dut.clk, 2)
    dut.rst.value = 0
    out = AxisMonitor(AxisBus(dut, "m"), dut.clk)
    await source.send([(1000, 0)] * 20)
    await wait_beats(out, 20)
    assert out.beats[-1][0] == 1000, f"1000 in, {out.beats[-1][0]} out"
