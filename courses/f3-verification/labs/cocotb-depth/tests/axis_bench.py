# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A small AXI4-Stream kit for cocotb tests. Yours to finish.

    AxisBus         finds the signals of one stream by prefix       (finished)
    AxisSource      offers beats, and holds each until it is taken  (finished)
    AxisSink        takes beats                                     (step 1: it never says no)
    AxisMonitor     records beats                                   (step 2: it checks no rules)
    wait_beats      waits for n beats                               (step 3: it can wait for ever)
    Scoreboard      compares                                        (step 4: it ignores tlast)

The timing rule for all of it: after `await RisingEdge(clk)`, a signal reads as it was just before
the edge. A write lands just after the edge.
"""
import random

import cocotb
from cocotb.triggers import RisingEdge


class AxisBus:
    def __init__(self, dut, prefix):
        self.name = prefix
        self.tdata = getattr(dut, f"{prefix}_tdata")
        self.tvalid = getattr(dut, f"{prefix}_tvalid")
        self.tready = getattr(dut, f"{prefix}_tready")
        self.tlast = getattr(dut, f"{prefix}_tlast", None)

    def moved(self):
        """True when a beat crossed on the edge we just waited for."""
        return self.tvalid.value == 1 and self.tready.value == 1

    def beat(self):
        return int(self.tdata.value), int(self.tlast.value) if self.tlast is not None else 0


class AxisSource:
    """Offers beats and keeps offering each one until it is taken. `gap` is the chance of an idle clock."""

    def __init__(self, bus, clk, gap=0.0, seed=1):
        self.bus, self.clk, self.gap, self.rng = bus, clk, gap, random.Random(seed)
        bus.tvalid.value = 0
        bus.tdata.value = 0
        bus.tlast.value = 0

    async def send(self, beats):
        for data, last in beats:
            while self.rng.random() < self.gap:
                await RisingEdge(self.clk)
            self.bus.tdata.value = data
            self.bus.tlast.value = last
            self.bus.tvalid.value = 1
            await RisingEdge(self.clk)
            while self.bus.tready.value != 1:
                await RisingEdge(self.clk)
            self.bus.tvalid.value = 0


class AxisSink:
    """Drives tready."""

    def __init__(self, bus, clk, stall=0.0, seed=2):
        self.bus, self.clk, self.stall, self.rng = bus, clk, stall, random.Random(seed)
        bus.tready.value = 0
        cocotb.start_soon(self._run())

    async def _run(self):
        # Step 1. Make `stall` the chance, each clock, of tready being 0. Then add the other legal
        # sink, stall="after_valid": keep tready at 0 until tvalid has been seen, raise it for one
        # clock, and start again.
        while True:
            self.bus.tready.value = 1
            await RisingEdge(self.clk)


class AxisMonitor:
    """Records every beat in `beats`, and the clock it moved on in `clocks`."""

    def __init__(self, bus, clk):
        self.bus, self.clk = bus, clk
        self.beats, self.clocks = [], []
        self.stalls = 0
        cocotb.start_soon(self._run())

    async def _run(self):
        # Step 2. When tvalid was 1 and tready was 0 on the last edge, the same beat must still be
        # there now. Remember what was offered, and assert that it is. Count those clocks in
        # `stalls` too, so a test can tell whether anything ever pushed back.
        clock = 0
        while True:
            await RisingEdge(self.clk)
            clock += 1
            if self.bus.moved():
                self.beats.append(self.bus.beat())
                self.clocks.append(clock)


async def wait_beats(monitor, n):
    """Wait until the monitor has seen n beats."""
    # Step 3. Give up, with an assert that says how far it got, when 2,000 clocks pass and nothing moves.
    while len(monitor.beats) < n:
        await RisingEdge(monitor.clk)


class Scoreboard:
    def __init__(self, name="out"):
        self.name, self.checks = name, 0

    def compare(self, got, want, show=str):
        # Step 4. A beat is (data, last). This looks at half of it.
        for i, (g, w) in enumerate(zip(got, want)):
            assert g[0] == w[0], f"{self.name} beat {i}: got {show(g)}, expected {show(w)}"
            self.checks += 1
        assert len(got) == len(want), f"{self.name}: {len(got)} beats, expected {len(want)}"

    def finish(self):
        assert self.checks > 0, f"{self.name}: nothing was compared"
        return self.checks
