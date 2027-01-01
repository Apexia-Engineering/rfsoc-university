# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F3 module 3: an AXI4-Stream test for iq_pack. Yours to finish, with axis_bench.py beside it."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles

from axis_bench import AxisBus, AxisMonitor, AxisSink, AxisSource, Scoreboard, wait_beats


def packets(rng, count, longest=8):
    """Random packets as a flat list of (sample, last). Every length is even."""
    beats = []
    for _ in range(count):
        n = 2 * rng.randint(1, longest)
        beats += [(rng.getrandbits(16), i == n - 1) for i in range(n)]
    return beats


def model(beats):
    """What must come out: I in the low half, Q in the high half, Q's tlast."""
    return [(q << 16 | i, int(last)) for (i, _), (q, last) in zip(beats[::2], beats[1::2])]


async def run(dut, beats, gap=0.0, stall=0.0):
    """Send the beats, collect the pairs, check every one. Returns the output monitor."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    source = AxisSource(AxisBus(dut, "s"), dut.clk, gap)
    dut.m_tready.value = 0
    dut.rst.value = 1
    await ClockCycles(dut.clk, 2)
    dut.rst.value = 0
    AxisSink(AxisBus(dut, "m"), dut.clk, stall)
    out = AxisMonitor(AxisBus(dut, "m"), dut.clk)

    want = model(beats)
    sending = cocotb.start_soon(source.send(beats))
    await wait_beats(out, len(want))
    await sending
    await ClockCycles(dut.clk, 10)               # a beat too many would show up here
    score = Scoreboard("m")
    score.compare(out.beats, want, lambda b: f"0x{b[0]:08X} last={b[1]}")
    dut._log.info("%d pairs checked, %d clocks of backpressure", score.finish(), out.stalls)
    return out


# timeout_time stops a test that hangs. It is the last line of defence: it says that something
# never happened, but not what.
@cocotb.test(timeout_time=1, timeout_unit="ms")
async def full_speed(dut):
    """Nobody waits, so a pair should come out every two clocks. Does this test know that?"""
    await run(dut, packets(random.Random(1), 50))


# Step 5. Use out.clocks above to check the speed. Then add a test with gaps and stalls, and one
# whose sink waits for tvalid.
