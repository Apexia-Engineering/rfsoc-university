# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F3 module 3: the AXI4-Stream kit at work on iq_pack (reference answer)."""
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


@cocotb.test()
async def full_speed(dut):
    """Nobody waits: a pair every two clocks, exactly."""
    beats = packets(random.Random(1), 50)
    out = await run(dut, beats)
    took = out.clocks[-1] - out.clocks[0]
    assert took == 2 * (len(out.beats) - 1), f"{len(out.beats)} pairs took {took} clocks, not two each"


@cocotb.test()
async def gaps_and_stalls(dut):
    out = await run(dut, packets(random.Random(2), 200), gap=0.3, stall=0.7)
    assert out.stalls > 100, f"only {out.stalls} clocks of backpressure: this test did not test much"


@cocotb.test()
async def sink_waits_for_valid(dut):
    """A sink may keep tready low until it sees tvalid. A source that waits for tready then hangs."""
    await run(dut, packets(random.Random(3), 20), stall="after_valid")
