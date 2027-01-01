# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F3 capstone, part 1: verify axis_fifo. Yours to write.

Before you write a line of Python, write the plan. One row per line of the specification at the top
of rtl/axis_fifo.sv: which test would fail if that line were not true?

    line  what it says                          stimulus that could break it     the check
    1     order, tlast, nothing lost            ...                              ...
    2     holds exactly DEPTH                   ...                              ...
    3     level                                 ...                              ...
    4     AXI rules                             ...                              ...
    5     one beat per clock                    ...                              ...
    6     reset at any time                     ...                              ...

../axis.py gives you a source, a sink, a monitor that checks the AXI rules, and a scoreboard.
../fcov.py gives you coverage. Use it to find out whether your traffic ever fills the FIFO.
"""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles

from axis import AxisBus, AxisMonitor, AxisSink, AxisSource, Scoreboard, wait_beats


@cocotb.test(timeout_time=1, timeout_unit="ms")
async def a_few_beats(dut):
    """Fifty beats with a few gaps and a few stalls. Is the FIFO ever full? Is it ever half full?"""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    source = AxisSource(AxisBus(dut, "s"), dut.clk, gap=0.5)
    AxisSink(AxisBus(dut, "m"), dut.clk, stall=0.2)
    dut.rst.value = 1
    await ClockCycles(dut.clk, 2)
    dut.rst.value = 0
    out = AxisMonitor(AxisBus(dut, "m"), dut.clk)

    rng = random.Random(1)
    beats = [(rng.getrandbits(16), 0) for _ in range(50)]
    await source.send(beats)
    await wait_beats(out, len(beats))
    board = Scoreboard("m")
    board.compare(out.beats, beats)
    board.finish()
