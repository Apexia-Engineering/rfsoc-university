# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A small AXI4-Stream kit for cocotb tests: a source, a sink, a monitor and a scoreboard.

    bus = AxisBus(dut, "s")                  s_tdata, s_tvalid, s_tready and, if it exists, s_tlast
    AxisSource(bus, clk, gap=0.2)            await source.send([(data, last), ...])
    AxisSink(bus, clk, stall=0.5)            takes beats; stall="after_valid" waits to be asked
    AxisMonitor(bus, clk)                    .beats fills up; breaking a rule of AXI fails the test
    Scoreboard("out")                        .compare(got, want) and .finish()

This is the reference answer to F3 module 3, and the capstone uses it. Everything here follows one
rule: after `await RisingEdge(clk)`, a signal reads as it was just before the edge, which is what a
flip-flop on that edge sees, and a write lands just after the edge, which is when a flip-flop's
output changes. So the testbench behaves like one more block on the same clock.

For real projects use cocotbext-axi, which does this and much more. This one is short enough to read.
"""
from __future__ import annotations

import random

import cocotb
from cocotb.triggers import RisingEdge


class AxisBus:
    """The signals of one stream, found by prefix."""

    def __init__(self, dut, prefix: str):
        self.name = prefix
        self.tdata = getattr(dut, f"{prefix}_tdata")
        self.tvalid = getattr(dut, f"{prefix}_tvalid")
        self.tready = getattr(dut, f"{prefix}_tready")
        self.tlast = getattr(dut, f"{prefix}_tlast", None)

    def moved(self) -> bool:
        """True when a beat crossed on the edge we just waited for."""
        return self.tvalid.value == 1 and self.tready.value == 1

    def beat(self) -> tuple[int, int]:
        """(data, last) as unsigned integers. An X here is an error worth stopping for."""
        for sig in (self.tdata, self.tlast):
            if sig is not None and not sig.value.is_resolvable:
                raise AssertionError(f"{self.name}: a beat moved with {sig._name} = {sig.value}")
        return int(self.tdata.value), int(self.tlast.value) if self.tlast is not None else 0


def show(beat: tuple[int, int]) -> str:
    return f"0x{beat[0]:X}{' (last)' if beat[1] else ''}"


class AxisSource:
    """Offers beats and keeps offering each one until it is taken. `gap` is the chance of an idle clock."""

    def __init__(self, bus: AxisBus, clk, gap: float = 0.0, seed: int = 1):
        self.bus, self.clk, self.gap, self.rng = bus, clk, gap, random.Random(seed)
        bus.tvalid.value = 0
        bus.tdata.value = 0
        if bus.tlast is not None:
            bus.tlast.value = 0

    async def send(self, beats) -> None:
        for data, last in beats:
            while self.rng.random() < self.gap:
                await RisingEdge(self.clk)
            self.bus.tdata.value = data
            if self.bus.tlast is not None:
                self.bus.tlast.value = last
            self.bus.tvalid.value = 1
            await RisingEdge(self.clk)
            while self.bus.tready.value != 1:
                await RisingEdge(self.clk)
            self.bus.tvalid.value = 0        # the next beat, if there is one, sets it back in the same instant


class AxisSink:
    """Drives tready. `stall` is the chance of a clock with tready low, or the word "after_valid"."""

    def __init__(self, bus: AxisBus, clk, stall: float | str = 0.0, seed: int = 2):
        self.bus, self.clk, self.stall, self.rng = bus, clk, stall, random.Random(seed)
        bus.tready.value = 0
        self.task = cocotb.start_soon(self._run())

    async def _run(self) -> None:
        while True:
            if self.stall == "after_valid":  # legal, and the quickest way to find a source that waits
                await RisingEdge(self.clk)
                self.bus.tready.value = self.bus.tvalid.value == 1 and self.bus.tready.value != 1
            else:
                self.bus.tready.value = self.rng.random() >= self.stall
                await RisingEdge(self.clk)


class AxisMonitor:
    """Records every beat in `beats`, and fails the test if the source breaks a rule of AXI4-Stream."""

    def __init__(self, bus: AxisBus, clk):
        self.bus, self.clk = bus, clk
        self.beats: list[tuple[int, int]] = []
        self.clocks: list[int] = []          # the clock number each beat moved on
        self.stalls = 0                      # clocks with valid high and ready low: did anything push back?
        self.task = cocotb.start_soon(self._run())

    async def _run(self) -> None:
        offered = None                       # a beat that was offered and not taken
        clock = 0
        while True:
            await RisingEdge(self.clk)
            clock += 1
            valid = self.bus.tvalid.value == 1
            if offered is not None:
                assert valid, f"{self.bus.name}: tvalid dropped before the beat was taken"
                now = self.bus.beat()
                assert now == offered, f"{self.bus.name}: the beat changed while it waited, from {show(offered)} to {show(now)}"
            if self.bus.moved():
                self.beats.append(self.bus.beat())
                self.clocks.append(clock)
                offered = None
            elif valid:
                self.stalls += 1
                offered = self.bus.beat()


async def wait_beats(monitor: AxisMonitor, n: int, limit: int = 2000) -> None:
    """Wait until the monitor has seen n beats. Give up when `limit` clocks pass with none moving."""
    quiet, seen = 0, len(monitor.beats)
    while len(monitor.beats) < n:
        await RisingEdge(monitor.clk)
        quiet = 0 if len(monitor.beats) != seen else quiet + 1
        seen = len(monitor.beats)
        assert quiet < limit, f"{monitor.bus.name}: stuck after {seen} of {n} beats, {limit} clocks with nothing moving"


class Scoreboard:
    """Compares sequences, counts what it compared, and fails if that was nothing."""

    def __init__(self, name: str = "out"):
        self.name, self.checks = name, 0

    def compare(self, got, want, show=str) -> None:
        for i, (g, w) in enumerate(zip(got, want)):
            assert g == w, f"{self.name} beat {i}: got {show(g)}, expected {show(w)}"
            self.checks += 1
        assert len(got) == len(want), f"{self.name}: {len(got)} beats, expected {len(want)}"

    def finish(self) -> int:
        assert self.checks > 0, f"{self.name}: nothing was compared"
        return self.checks
