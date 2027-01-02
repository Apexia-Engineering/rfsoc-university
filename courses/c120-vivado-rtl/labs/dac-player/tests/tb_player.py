# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""dac_player and its RAM. Word k of the table is 0x1000 + k, so a lost, repeated or late word
is plain to see, and a zero can only mean "not playing"."""
from __future__ import annotations

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, Timer

BASE = 0x1000


class Bench:
    def __init__(self, dut):
        self.dut, self.words, self.starts, self.recording = dut, [], [], False

    async def start(self, ready=1):
        d = self.dut
        for s in (d.aresetn, d.enable, d.last, d.a_en, d.a_we, d.a_addr, d.a_din):
            s.value = 0
        d.m_axis_tready.value = ready
        cocotb.start_soon(Clock(d.aclk, 3256, unit="ps").start())
        cocotb.start_soon(Clock(d.a_clk, 10, unit="ns").start())
        await self.clocks(4)
        d.aresetn.value = 1
        cocotb.start_soon(self.dac())
        for k in range(64):
            await self.poke(k, BASE + k)

    async def poke(self, word, value, strobes=0xF):
        """One write, as the AXI BRAM Controller makes it."""
        d = self.dut
        await FallingEdge(d.a_clk)
        d.a_en.value, d.a_we.value, d.a_addr.value, d.a_din.value = 1, strobes, 4 * word, value
        await FallingEdge(d.a_clk)
        d.a_en.value, d.a_we.value = 0, 0

    async def clocks(self, n):
        for _ in range(n):
            await FallingEdge(self.dut.aclk)

    async def dac(self):
        """Takes a word on every clock. It looks at neither TVALID nor anything else."""
        d = self.dut
        while True:
            await FallingEdge(d.aclk)
            if self.recording:
                self.words.append(int(d.m_axis_tdata.value))
                if int(d.loop_start.value):
                    self.starts.append(len(self.words) - 1)

    async def play(self, last, clocks):
        d = self.dut
        self.words.clear()
        self.starts.clear()
        self.recording = True
        d.last.value, d.enable.value = last, 1
        await self.clocks(clocks)

    def since_start(self):
        """Everything from the first word that is not zero."""
        first = next((k for k, w in enumerate(self.words) if w), None)
        assert first is not None, "nothing but zeros came out"
        return first, self.words[first:]


@cocotb.test()
async def no_seam(dut):
    """Word 0 follows the last word on the next clock, for a power of two and for other lengths."""
    tb = Bench(dut)
    await tb.start()
    for length in (64, 37, 5, 2, 1):
        await tb.play(length - 1, 6 * length + 20)
        _, got = tb.since_start()
        want = [BASE + k % length for k in range(len(got))]
        bad = next((k for k, (a, b) in enumerate(zip(got, want)) if a != b), None)
        assert bad is None, (f"loop of {length}: word {bad} is 0x{got[bad]:X}, expected 0x{want[bad]:X}, "
                             f"{'at' if bad % length == 0 else 'after'} a loop start")
        dut.enable.value = 0
        await tb.clocks(length + 10)


@cocotb.test()
async def loop_start_marks_word_zero(dut):
    tb = Bench(dut)
    await tb.start()
    await tb.play(36, 200)
    first, _ = tb.since_start()
    want = list(range(first, len(tb.words), 37))
    assert tb.starts == want, f"loop_start at {tb.starts[:4]}, word 0 at {want[:4]}"


@cocotb.test()
async def stops_at_the_end_with_zeros(dut):
    """enable low in the middle: the loop is finished, and then the DAC gets zeros, not the last word."""
    tb = Bench(dut)
    await tb.start()
    await tb.play(36, 60)
    dut.enable.value = 0
    await tb.clocks(80)
    _, got = tb.since_start()
    played = [w for w in got if w]
    assert len(played) % 37 == 0 and played[-1] == BASE + 36, f"stopped after {len(played)} words"
    assert got[:len(played)] == played, "a zero in the middle of the loop"
    assert not any(got[len(played):]), "something other than zero after the end"
    assert int(dut.playing.value) == 0
    await tb.play(36, 60)
    _, got = tb.since_start()
    assert got[0] == BASE, "the second start must begin with word 0"


@cocotb.test()
async def length_changes_only_at_a_loop_start(dut):
    tb = Bench(dut)
    await tb.start()
    await tb.play(30, 40)
    dut.last.value = 9
    await tb.clocks(80)
    _, got = tb.since_start()
    want = [*range(31), *range(31)] + [k % 10 for k in range(len(got))]
    assert got == [BASE + k for k in want[:len(got)]], "the new length was used in the middle of a loop"


@cocotb.test()
async def waits_for_the_tile(dut):
    """TREADY low means the DAC tile has not started. Word 0 must not be spent on it."""
    tb = Bench(dut)
    await tb.start(ready=0)
    await tb.play(20, 50)
    assert not any(tb.words)
    dut.m_axis_tready.value = 1
    await tb.clocks(50)
    _, got = tb.since_start()
    assert got == [BASE + k % 21 for k in range(len(got))]


@cocotb.test()
async def rewrite_while_playing(dut):
    """Port A has byte enables and its own clock. A new value is heard on a later loop."""
    tb = Bench(dut)
    await tb.start()
    await tb.play(15, 20)
    await tb.poke(3, 0xFFFFABCD, strobes=0b0011)
    await tb.clocks(60)
    assert tb.words[-16:].count(0xABCD) == 1, "the two low bytes were written, the two high ones were not"
    await FallingEdge(dut.a_clk)
    dut.a_en.value, dut.a_addr.value = 1, 4 * 3
    await FallingEdge(dut.a_clk)
    await Timer(1, unit="ps")
    assert int(dut.a_dout.value) == 0xABCD
