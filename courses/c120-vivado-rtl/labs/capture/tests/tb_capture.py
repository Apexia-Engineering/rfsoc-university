# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""capture_path with a counter for an RF-ADC and a DMA that stalls.

The "ADC" sends a counter, one beat per clock, and never looks at a ready signal. Every lost,
repeated or swapped beat then shows as a step that is not one."""
from __future__ import annotations

import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, Timer

ADC_PS, MEM_PS = 3256, 3334                 # 307.2 and 300 MHz, rounded to even picoseconds
DEPTH = 32


class Bench:
    """Everything is driven and read on falling edges, half a clock away from the edges that count."""

    def __init__(self, dut):
        self.dut, self.n, self.skip, self.got = dut, 0, set(), []
        self.stall = 0                      # memory clocks left with TREADY low

    async def start(self):
        d = self.dut
        for s in (d.adc_aresetn, d.arm, d.trig_en, d.trig, d.beats, d.s_axis_tdata, d.s_axis_tvalid, d.m_axis_tready):
            s.value = 0
        cocotb.start_soon(Clock(d.adc_aclk, ADC_PS, unit="ps").start())
        cocotb.start_soon(Clock(d.mem_aclk, MEM_PS, unit="ps").start())
        await self.clocks(4)
        d.adc_aresetn.value = 1
        cocotb.start_soon(self.adc())
        cocotb.start_soon(self.dma())
        await self.clocks(4)

    async def clocks(self, n):
        for _ in range(n):
            await FallingEdge(self.dut.adc_aclk)

    async def adc(self):
        d = self.dut
        while True:
            await FallingEdge(d.adc_aclk)
            self.n += 1
            ok = self.n not in self.skip
            d.s_axis_tvalid.value = int(ok)
            d.s_axis_tdata.value = self.n if ok else 0xDEAD

    async def dma(self):
        """Takes beats, and checks that the stream holds still while it is made to wait."""
        d, held = self.dut, None
        while True:
            await FallingEdge(d.mem_aclk)
            ready = self.stall == 0
            self.stall = max(0, self.stall - 1)
            d.m_axis_tready.value = int(ready)
            await Timer(1, unit="ps")       # what is on the wires now is what the next edge takes
            beat = (int(d.m_axis_tdata.value), int(d.m_axis_tlast.value)) if int(d.m_axis_tvalid.value) else None
            if held is not None:
                assert beat == held, "TDATA, TLAST or TVALID changed while the DMA was not ready"
            held = None if ready else beat
            if beat and ready:
                self.got.append(beat)

    async def arm(self, beats, trig_en=0):
        d = self.dut
        self.got.clear()
        await self.clocks(1)
        d.arm.value, d.beats.value, d.trig_en.value = 1, beats, trig_en
        await self.clocks(1)
        d.arm.value = 0

    async def finish(self, beats):
        d = self.dut
        for _ in range(4 * beats + 20 * DEPTH):
            if int(d.done.value) and len(self.got) >= beats:
                break
            await self.clocks(1)
        await self.clocks(20)               # anything after the last beat is one too many
        assert int(d.done.value) == 1, f"no done: {len(self.got)} of {beats} beats arrived"
        assert int(d.busy.value) == 0, "done and still busy"
        lasts = [k for k, (_, last) in enumerate(self.got) if last]
        assert len(self.got) == beats, f"{len(self.got)} beats arrived, asked for {beats}"
        assert lasts == [beats - 1], f"TLAST on beats {lasts}, expected only on {beats - 1}"
        return [v for v, _ in self.got]

    def flags(self):
        return int(self.dut.overflow.value), int(self.dut.gap.value)


def steps(values):
    return [b - a for a, b in zip(values, values[1:])]


@cocotb.test()
async def exact_length_and_order(dut):
    """Packets of many lengths, back to back: every beat once, in order, TLAST on the last."""
    tb = Bench(dut)
    await tb.start()
    for beats in (1, 2, 3, 37, DEPTH, 300):
        await tb.arm(beats)
        values = await tb.finish(beats)
        assert all(s == 1 for s in steps(values)), f"{beats} beats: not consecutive"
        assert tb.flags() == (0, 0), f"{beats} beats: overflow, gap = {tb.flags()}"


@cocotb.test()
async def short_stalls_lose_nothing(dut):
    """The DMA stops for less time than the FIFO can cover, and there is no hole."""
    tb = Bench(dut)
    await tb.start()
    rng = random.Random(3)
    await tb.arm(160)
    for _ in range(3):
        tb.stall = rng.randrange(6, 9)
        await tb.clocks(45)
    values = await tb.finish(160)
    assert all(s == 1 for s in steps(values))
    assert tb.flags() == (0, 0)


@cocotb.test()
async def long_stall_is_reported(dut):
    """The DMA stops for longer than the FIFO lasts. Beats are lost, and the flag says so."""
    tb = Bench(dut)
    await tb.start()
    await tb.arm(400)
    await tb.clocks(60)
    tb.stall = 3 * DEPTH
    values = await tb.finish(400)
    jumps = [s for s in steps(values) if s != 1]
    assert tb.flags() == (1, 0), "beats were lost and overflow is not set"
    assert jumps and all(j > 1 for j in jumps), f"steps {jumps}: a lost beat can only be a jump forward"
    assert sum(j - 1 for j in jumps) > DEPTH, "the stall was three FIFOs long"
    await tb.arm(20)
    values = await tb.finish(20)
    assert all(s == 1 for s in steps(values)) and tb.flags() == (0, 0), "arm must clear the flag"


@cocotb.test()
async def trigger_picks_the_first_beat(dut):
    """Armed with trig_en, nothing moves until trig, and beat 0 is the beat that was there with it."""
    tb = Bench(dut)
    await tb.start()
    await tb.arm(25, trig_en=1)
    await tb.clocks(50)
    assert not tb.got and int(dut.busy.value) == 1 and int(dut.done.value) == 0
    assert tb.flags() == (0, 0), "waiting for a trigger is not a gap"
    await tb.clocks(1)
    dut.trig.value = 1
    await Timer(1, unit="ps")
    at = int(dut.s_axis_tdata.value)
    await tb.clocks(1)
    dut.trig.value = 0
    values = await tb.finish(25)
    assert values[0] == at, f"first beat is {values[0]}, the trigger came with {at}"


@cocotb.test()
async def a_hole_in_the_input_is_reported(dut):
    """The input skips a clock. Nothing is lost, and gap says that the samples are not evenly spaced."""
    tb = Bench(dut)
    await tb.start()
    await tb.arm(60)
    tb.skip.add(tb.n + 30)
    values = await tb.finish(60)
    assert [s for s in steps(values) if s != 1] == [2]
    assert tb.flags() == (0, 1)
    await tb.arm(5)
    await tb.finish(5)
    assert tb.flags() == (0, 0)


@cocotb.test()
async def arm_rules(dut):
    """Arming with beats = 0 does nothing, and arming again while busy does not disturb the capture."""
    tb = Bench(dut)
    await tb.start()
    await tb.arm(0)
    await tb.clocks(10)
    assert int(dut.busy.value) == 0 and not tb.got
    await tb.arm(50)
    await tb.clocks(10)
    dut.arm.value, dut.beats.value = 1, 7
    await tb.clocks(1)
    dut.arm.value = 0
    values = await tb.finish(50)
    assert all(s == 1 for s in steps(values))
