# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""220 module 3: two boards with PPS and a time of day.

A simulated second is 3072 clocks, 100,000 times shorter than the real one. One clock in 3072 is
326 parts per million, so the oscillator errors here are much larger than any real ones.
"""
from __future__ import annotations

import random
from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge, Timer

import c220lab

LAB = Path(__file__).resolve().parent.parent
T = 3256                     # board A's clock period in ps
SECOND = 3072 * T            # a simulated second in ps, exact for board A


class Board:
    def __init__(self, dut, name: str, period: int):
        self.period = period
        for s in ("clk", "pps", "set_valid", "set_sec", "start_arm", "start_sec", "start_tick",
                  "sec", "tick", "last_count", "pps_lost", "start"):
            setattr(self, s, getattr(dut, f"{s}_{name}"))
        for s in ("pps", "set_valid", "set_sec", "start_arm", "start_sec", "start_tick"):
            getattr(self, s).value = 0
        self.started, self.label = None, None
        cocotb.start_soon(Clock(self.clk, period, unit="ps").start())
        cocotb.start_soon(self.watch())

    async def watch(self):
        while True:
            await RisingEdge(self.start)
            self.started = cocotb.utils.get_sim_time(unit="ps")
            await ReadOnly()
            self.label = int(self.sec.value), int(self.tick.value)

    async def pulse(self, valid, **values):
        await FallingEdge(self.clk)
        for k, v in values.items():
            getattr(self, k).value = v
        valid.value = 1
        await FallingEdge(self.clk)
        valid.value = 0

    async def set_time(self, sec: int):
        await self.pulse(self.set_valid, set_sec=sec)

    async def start_at(self, sec: int, tick: int):
        await self.pulse(self.start_arm, start_sec=sec, start_tick=tick)


async def pps_source(boards, jitter_ps: int = 0, seed: int = 3, drop: set[int] = frozenset()):
    """The same PPS to both boards. Board B's cable is 1.3 ns longer."""
    rng = random.Random(seed)
    k = 0
    await Timer(1000, unit="ps")
    while True:
        late = rng.randint(0, jitter_ps) if jitter_ps else 0
        await Timer(late + 1, unit="ps")
        if k not in drop:
            boards[0].pps.value = 1
            await Timer(1300, unit="ps")
            boards[1].pps.value = 1
            await Timer(40 * T - 1300, unit="ps")
            for b in boards:
                b.pps.value = 0
        else:
            await Timer(40 * T, unit="ps")
        await Timer(SECOND - 40 * T - late - 1, unit="ps")
        k += 1


async def setup(dut, period_b: int = T, **pps):
    dut.rst.value = 1
    boards = Board(dut, "a", T), Board(dut, "b", period_b)
    for _ in range(4):
        await RisingEdge(dut.clk_b)
    await FallingEdge(dut.clk_b)
    dut.rst.value = 0
    cocotb.start_soon(pps_source(boards, **pps))
    await Timer(SECOND // 2, unit="ps")           # the middle of second 0, a safe time to write
    return boards


@cocotb.test()
async def same_second_same_start(dut):
    """Set both clocks in the middle of a second, arm a start, and both boards start together."""
    a, b = await setup(dut)
    for x in (a, b):
        await x.set_time(1000)
        await x.start_at(1002, 100)
    await Timer(3 * SECOND, unit="ps")
    assert int(a.sec.value) == int(b.sec.value) == 1002
    assert a.started and b.started, "a board never started"
    gap = b.started - a.started
    dut._log.info("board B started %d ps after board A", gap)
    assert abs(gap) <= T, f"{gap} ps apart"
    for x in (a, b):                              # start is a register, so it comes one tick after the match
        assert x.label == (1002, 101), f"asked to start at 1002 + 100, started at {x.label}"


@cocotb.test()
async def count_gives_the_frequency_error(dut):
    """A free-running board B is 0.123 % fast. Its PPS count says so, to one clock per second."""
    a, b = await setup(dut, period_b=3252)
    counts = []
    for _ in range(8):
        await Timer(SECOND, unit="ps")
        counts.append((int(a.last_count.value), int(b.last_count.value)))
    counts = counts[2:]                               # the first counts include the time before reset ended
    dut._log.info("counts (A, B): %s", counts)
    assert {ca for ca, _ in counts} == {3072}
    mean_b = sum(cb for _, cb in counts) / len(counts)
    assert abs(mean_b - SECOND / 3252) < 0.25
    assert {cb for _, cb in counts} <= {3075, 3076}, "one clock of scatter is the most a clean PPS can give"


@cocotb.test()
async def a_late_write_is_exactly_one_second_wrong(dut):
    """Software writes 1000 to both boards. Board B's write lands just after the PPS edge."""
    a, b = await setup(dut)
    await a.set_time(1000)
    while int(a.sec.value) != 1000:
        await RisingEdge(a.clk)
        await ReadOnly()
    await b.set_time(1000)
    await Timer(3 * SECOND + SECOND // 2, unit="ps")
    sa, sb, ta, tb = (int(x.value) for x in (a.sec, b.sec, a.tick, b.tick))
    dut._log.info("board A %d + %d, board B %d + %d", sa, ta, sb, tb)
    assert sa - sb == 1, "the error is a whole second"
    assert abs(ta - tb) <= 2, "and the ticks agree, so nothing else looks wrong"


@cocotb.test()
async def a_missing_pps_is_reported(dut):
    """One lost pulse: pps_lost rises, the count doubles, and sec is now one behind."""
    a, _ = await setup(dut, drop={3})
    await a.set_time(1000)
    await Timer(2 * SECOND, unit="ps")
    assert a.pps_lost.value == 0
    await Timer(SECOND + SECOND // 4, unit="ps")
    assert a.pps_lost.value == 1
    await Timer(SECOND, unit="ps")
    assert a.pps_lost.value == 0 and int(a.last_count.value) == 2 * 3072
    assert int(a.sec.value) == 1002, "four seconds after second 0 it should read 1003"


@cocotb.test()
async def pps_jitter_shows_in_the_count(dut):
    """20 ns of PPS jitter moves the count by several clocks either way."""
    a, _ = await setup(dut, jitter_ps=20000)
    counts = []
    for _ in range(10):
        await Timer(SECOND, unit="ps")
        counts.append(int(a.last_count.value))
    counts = counts[2:]
    dut._log.info("counts: %s", counts)
    assert max(counts) - min(counts) >= 4
    assert all(abs(c - 3072) <= 20000 // T + 1 for c in counts)


@pytest.mark.parametrize("lang", c220lab.LANGS)
def test_pps_timestamp(lang):
    c220lab.run(LAB, lang, ["pps_timestamp", "two_boards"], "two_boards", "test_pps_timestamp")
