# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F3 capstone: verify axis_fifo (reference answer). One test per line of its specification."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, RisingEdge

from axis import AxisBus, AxisMonitor, AxisSink, AxisSource, Scoreboard, wait_beats
from fcov import Coverage, Cross, Point

DEPTH = 16


def packets(rng, count):
    """`count` beats in packets of 1 to 6, so that one-beat packets are common."""
    beats, left = [], 0
    while len(beats) < count:
        left = left or rng.randint(1, 6)
        left -= 1
        beats.append((rng.getrandbits(16), int(left == 0)))
    beats[-1] = (beats[-1][0], 1)
    return beats


def traffic_plan():
    """Every region of the level, with every kind of clock: nothing, in, out, both, and blocked."""
    level = Point("level", lambda n: {0: "empty", 1: "one", DEPTH - 1: "one left", DEPTH: "full"}.get(n, "between"),
                  ["empty", "one", "between", "one left", "full"])
    moves = Point("moves", lambda m: m, ["none", "in", "out", "both"])
    pushing = Point("pushing", lambda p: "yes" if p else "no", ["no", "yes"])

    def impossible(lev, mov, *_):
        return (lev == "empty" and mov in ("out", "both")) or (lev == "full" and mov in ("in", "both"))

    return Coverage(Cross(level, moves, ignore=impossible), Cross(level, pushing))


class Bench:
    def __init__(self, dut, gap=0.0, stall=0.0, seed=1):
        cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
        self.dut = dut
        s, m = AxisBus(dut, "s"), AxisBus(dut, "m")
        self.source, self.sink = AxisSource(s, dut.clk, gap, seed), AxisSink(m, dut.clk, stall, seed + 1)
        self.s, self.m, self.plan = s, m, traffic_plan()

    async def start(self):
        self.dut.rst.value = 1
        await ClockCycles(self.dut.clk, 2)
        self.dut.rst.value = 0
        self.watch()

    def watch(self):
        """Fresh monitors, which take the FIFO to be empty now."""
        self.inp, self.out = AxisMonitor(self.s, self.dut.clk), AxisMonitor(self.m, self.dut.clk)
        self.watcher = cocotb.start_soon(self._watch_level())

    async def _watch_level(self):
        """Count beats in and out, and compare with `level` on every clock."""
        inside = 0
        while True:
            await RisingEdge(self.dut.clk)
            level = self.dut.level.value.to_unsigned()
            assert level == inside, f"level says {level}, but {inside} beats are inside"
            into, out = self.s.moved(), self.m.moved()
            self.plan.sample(level=inside, moves="both" if into and out else "in" if into else "out" if out else "none",
                             pushing=self.s.tvalid.value == 1)
            inside += into - out

    async def finish(self, want):
        await wait_beats(self.out, len(want))
        await ClockCycles(self.dut.clk, 5)
        board = Scoreboard("m")
        board.compare(self.out.beats, want, lambda b: f"0x{b[0]:04X} last={b[1]}")
        self.dut._log.info("%d beats checked, %d clocks of backpressure", board.finish(), self.out.stalls)


@cocotb.test(timeout_time=1, timeout_unit="ms")
async def capacity(dut):
    """Line 2: with the output stalled it takes exactly DEPTH beats, and gives all of them back."""
    b = Bench(dut, stall=1.0)
    await b.start()
    beats = packets(random.Random(1), DEPTH + 4)
    cocotb.start_soon(b.source.send(beats))
    await ClockCycles(dut.clk, 3 * DEPTH)
    assert len(b.inp.beats) == DEPTH, f"it took {len(b.inp.beats)} beats with the output stalled, not {DEPTH}"
    assert dut.s_tready.value == 0, "s_tready is still 1 when it is full"
    b.sink.stall = 0.0
    await b.finish(beats)


@cocotb.test(timeout_time=1, timeout_unit="ms")
async def full_speed(dut):
    """Line 5: a beat in and a beat out on every clock."""
    b = Bench(dut)
    await b.start()
    beats = packets(random.Random(2), 200)
    await b.source.send(beats)
    await b.finish(beats)
    for name, mon in (("in", b.inp), ("out", b.out)):
        took = mon.clocks[-1] - mon.clocks[0] + 1
        assert took == len(beats), f"{len(beats)} beats took {took} clocks to go {name}"


@cocotb.test(timeout_time=5, timeout_unit="ms")
async def traffic(dut):
    """Lines 1, 3 and 4, in random traffic that alternates between filling and draining."""
    b = Bench(dut, seed=cocotb.RANDOM_SEED)
    await b.start()
    rng = random.Random(cocotb.RANDOM_SEED)
    beats = packets(rng, 3000)
    sending = cocotb.start_soon(b.source.send(beats))
    while not sending.done():
        b.source.gap, b.sink.stall = rng.choice([(0.0, 0.9), (0.9, 0.0), (0.0, 0.2), (0.5, 0.5), (0.1, 1.0)])
        await ClockCycles(dut.clk, 60)
    b.sink.stall = 0.0
    await b.finish(beats)
    dut._log.info("%s", b.plan.report(20))
    assert b.plan.percent() == 100, b.plan.holes()


@cocotb.test(timeout_time=1, timeout_unit="ms")
async def reset_in_traffic(dut):
    """Line 6: a reset while beats are moving, and while more are being offered."""
    b = Bench(dut, stall=0.8)
    await b.start()
    first = cocotb.start_soon(b.source.send(packets(random.Random(3), 100)))
    await ClockCycles(dut.clk, 40)
    for task in (b.watcher, b.inp.task, b.out.task):     # the monitors may not judge a reset
        task.cancel()
    dut.rst.value = 1                                    # and the source keeps offering a beat
    await ClockCycles(dut.clk, 2)
    first.cancel()
    b.source.bus.tvalid.value = 0
    dut.rst.value = 0                                    # one reset only: a second, quiet one would hide fifo_f
    b.watch()
    beats = packets(random.Random(4), 30)
    await b.source.send(beats)
    await b.finish(beats)
