# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""201 module 3: measure four streams that started at random, and line them up.

The bench plays the part of four converter tiles. Every sample carries its own number, so a skew can
be read straight off the data. At each power-up a tile starts its word at a random sample and its FIFO
holds a random number of words. The design measures; Python, in the part of the driver, works out the
delays; the design applies them.
"""
from __future__ import annotations

import random
from collections import Counter

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

import c201lab

TILES, LANES, SAMP_W = 4, 8, 16
PERIOD = 20  # SYSREF period in clocks, short so the test is quick
MASK = (1 << SAMP_W) - 1


class Tiles:
    """Four tiles hearing the same signal. word(t, k) is what tile t puts out on fabric clock k."""

    def __init__(self, rng: random.Random):
        self.start = [rng.randrange(LANES) for _ in range(TILES)]  # divider phase
        self.held = [5 + rng.randrange(3) for _ in range(TILES)]  # words in the FIFO

    def first(self, t: int, k: int) -> int:
        """Number of the sample in lane 0."""
        return (k - self.held[t]) * LANES + self.start[t]

    def drive(self, dut, k: int, sysref_late: int = 0) -> None:
        data = mark = 0
        for t in range(TILES):
            for j in range(LANES):
                n = self.first(t, k) + j
                data |= (n & MASK) << ((t * LANES + j) * SAMP_W)
                if n % (PERIOD * LANES) == 0:  # the analog SYSREF marks this sample
                    mark |= 1 << (t * LANES + j)
        dut.din.value = data
        dut.marker.value = mark
        dut.sysref_rise.value = int((k - sysref_late) % PERIOD == 0)


def fields(value: int, width: int) -> list[int]:
    return [(value >> (t * width)) & ((1 << width) - 1) for t in range(TILES)]


def samples(dut) -> list[int]:
    """The number of the sample in lane 0 of each output stream."""
    return fields(int(dut.dout.value), LANES * SAMP_W)


async def power_up(dut, rng, sysref_late: int = 0):
    """One start, one measurement, one correction. Returns skews before and after, and the readings."""
    tiles = Tiles(rng)
    dut.rst.value = 1
    dut.amount.value = 0
    k = 1000
    for _ in range(2):
        tiles.drive(dut, k, sysref_late)
        await FallingEdge(dut.clk)
        k += 1
    dut.rst.value = 0
    for _ in range(2 * PERIOD + 10):
        tiles.drive(dut, k, sysref_late)
        await FallingEdge(dut.clk)
        k += 1
    first = [v & MASK for v in samples(dut)]
    before = [(first[0] - v) for v in first]
    count, lane = fields(int(dut.count.value), 8), fields(int(dut.lane.value), 4)
    assert int(dut.done.value) == (1 << TILES) - 1, "a marker never arrived"
    latency = [c * LANES + n for c, n in zip(count, lane)]
    delay = [max(latency) - v for v in latency]
    dut.amount.value = sum(d << (5 * t) for t, d in enumerate(delay))
    for _ in range(8):
        tiles.drive(dut, k, sysref_late)
        await FallingEdge(dut.clk)
        k += 1
    words = samples(dut)
    after = [((words[0] & MASK) - (v & MASK)) for v in words]
    return tiles, before, after, latency, words


@cocotb.test()
async def every_power_up_ends_aligned(dut):
    cocotb.start_soon(Clock(dut.clk, 2, unit="ns").start())
    rng = random.Random(1)
    seen = Counter()
    for _ in range(100):
        tiles, before, after, latency, words = await power_up(dut, rng)
        seen[tuple(before)] += 1
        want = [tiles.held[t] * LANES - tiles.start[t] for t in range(TILES)]
        assert latency == want, f"count x {LANES} + lane is {latency}, the tiles really sit at {want}"
        assert after == [0] * TILES, f"still skewed by {after} samples"
        assert len(set(words)) == 1, "every lane of every stream must match, not only lane 0"
    dut._log.info("before correction: %d different skews in 100 power-ups. After: 1", len(seen))
    assert len(seen) > 50


@cocotb.test()
async def a_late_pl_sysref_moves_every_reading_together(dut):
    """PL SYSREF caught one clock late: each latency reads one word less, and the skews do not change."""
    cocotb.start_soon(Clock(dut.clk, 2, unit="ns").start())
    _, _, after0, lat0, _ = await power_up(dut, random.Random(7))
    _, _, after1, lat1, _ = await power_up(dut, random.Random(7), sysref_late=1)
    assert [a - b for a, b in zip(lat0, lat1)] == [LANES] * TILES
    assert after0 == after1 == [0] * TILES


@pytest.mark.parametrize("hdl", c201lab.hdls())
def test_tile_align(hdl):
    c201lab.run(__file__, hdl, ["sample_delay", "marker_meter", "tile_align"], "tile_align", "test_tile_align")
