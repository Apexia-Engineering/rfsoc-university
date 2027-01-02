# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""cocotb tests for iq_packetizer: what an AXI DMA needs to see, and what the driver relies on."""
from __future__ import annotations

import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

BUSY, LOST, GAP, SENT = 1 << 31, 1 << 30, 1 << 29, (1 << 24) - 1
START = 1 << 31                                     # in the control word
SEEN = 1 << 28                                      # in the status word: the start bit, as the block saw it


class Bench:
    """Drives on the falling edge, half a clock away from the edge the design uses."""

    def __init__(self, dut):
        self.dut = dut
        self.n = 0                                  # the value of the next sample
        self.valid = lambda: True                   # does this clock carry a sample?
        self.ready = lambda: True                   # does the DMA side take a beat this clock?
        self.packets: list[list[int]] = [[]]        # samples received, a new list after each TLAST
        self.beats: list[int] = []                  # beats in each finished packet
        self.control = 0

    async def start(self):
        d = self.dut
        for s in (d.control, d.s_axis_tdata, d.s_axis_tvalid, d.m_axis_tready, d.aresetn):
            s.value = 0
        cocotb.start_soon(Clock(d.aclk, 3256, unit="ps").start())
        cocotb.start_soon(self._run())
        await self.clocks(5)
        d.aresetn.value = 1
        await self.clocks(5)

    async def clocks(self, k):
        for _ in range(k):
            await FallingEdge(self.dut.aclk)

    async def _run(self):
        d, held, beat = self.dut, None, 0
        while True:
            await FallingEdge(d.aclk)
            # What the output shows now is what the next rising edge will transfer.
            if d.m_axis_tvalid.value.is_resolvable and int(d.m_axis_tvalid.value):
                now = (int(d.m_axis_tdata.value), int(d.m_axis_tlast.value))
                assert held in (None, now), "TDATA or TLAST changed while TVALID waited for TREADY"
                take = bool(self.ready())
                held = None if take else now
                if take:
                    beat += 1
                    self.packets[-1] += [(now[0] >> (32 * k)) & 0xFFFFFFFF for k in range(4)]
                    if now[1]:
                        self.packets.append([])
                        self.beats.append(beat)
                        beat = 0
            else:
                assert held is None, "TVALID fell before TREADY"
                take = bool(self.ready())
            d.m_axis_tready.value = int(take)
            if self.valid():
                d.s_axis_tvalid.value = 1
                d.s_axis_tdata.value = self.n & 0xFFFFFFFF
                self.n += 1
            else:
                d.s_axis_tvalid.value = 0
                d.s_axis_tdata.value = 0xDEADBEEF

    async def ask(self, beats):
        """The driver's two writes: the length, then the start bit."""
        self.control = (self.control & START) | beats
        self.dut.control.value = self.control
        await self.clocks(3)
        self.control ^= START
        self.dut.control.value = self.control

    async def finish(self, count, limit=4000):
        for _ in range(limit):
            if len(self.beats) >= count:
                await self.clocks(3)
                return int(self.dut.status.value)
            await FallingEdge(self.dut.aclk)
        raise AssertionError(f"no TLAST after {limit} clocks; {len(self.packets[-1])} samples arrived")


@cocotb.test()
async def one_packet_is_exact(dut):
    """Every length from 1 to 9 beats: that many beats, one TLAST, samples in order, none missing."""
    b = Bench(dut)
    await b.start()
    for k, beats in enumerate(range(1, 10)):
        await b.ask(beats)
        status = await b.finish(k + 1)
        got = b.packets[k]
        assert b.beats[k] == beats, f"asked for {beats} beats, TLAST came after {b.beats[k]}"
        assert got == list(range(got[0], got[0] + 4 * beats)), "samples missing or out of order"
        assert status & ~SEEN == beats, f"status 0x{status:08X}"
        assert bool(status & SEEN) == bool(b.control & START), "software cannot tell which way to change start"


@cocotb.test()
async def nothing_moves_without_a_start(dut):
    """No beat after reset, none after a packet, and a change of length alone starts nothing."""
    b = Bench(dut)
    await b.start()
    dut.control.value = 7
    await b.clocks(40)
    assert b.packets == [[]], "a beat came out before any start"
    await b.ask(2)
    await b.finish(1)
    dut.control.value = b.control ^ 1
    await b.clocks(60)
    assert len(b.beats) == 1 and not b.packets[-1], "beats after TLAST"


@cocotb.test()
async def short_stalls_cost_nothing(dut):
    """One beat every four clocks leaves the DMA side up to three clocks to answer."""
    b = Bench(dut)
    await b.start()
    wait = {"n": 0}

    def ready():
        wait["n"] = 3 if wait["n"] == 0 else wait["n"] - 1
        return wait["n"] == 0
    b.ready = ready
    await b.ask(50)
    status = await b.finish(1)
    got = b.packets[0]
    assert got == list(range(got[0], got[0] + 200))
    assert not status & LOST


@cocotb.test()
async def long_stall_is_reported_and_still_ends(dut):
    """A 40-clock stall loses beats. The packet must still end, at the right length, with `lost` set."""
    b = Bench(dut)
    await b.start()
    clock = {"n": 0}

    def ready():
        clock["n"] += 1
        return not 60 <= clock["n"] < 100
    b.ready = ready
    await b.ask(40)
    status = await b.finish(1)
    got = b.packets[0]
    assert b.beats[0] == 40 and status & LOST and status & SENT == 40
    steps = [y - x for x, y in zip(got[3::4], got[4::4])]
    assert max(steps) > 1, "the stall should have cost samples"
    assert all((s - 1) % 4 == 0 for s in steps), "losses come in whole beats"
    await b.ask(5)                                  # the flag clears with the next packet
    assert not (await b.finish(2)) & LOST


@cocotb.test()
async def missing_samples_are_reported(dut):
    """A clock with no sample inside the packet sets `gap`. Before the first sample it does not."""
    b = Bench(dut)
    await b.start()
    rng = random.Random(1)
    b.valid = lambda: False
    await b.ask(6)
    await b.clocks(20)
    b.valid = lambda: True
    assert not (await b.finish(1)) & GAP
    b.valid = lambda: rng.random() < 0.8
    await b.ask(20)
    status = await b.finish(2)
    got = b.packets[1]
    assert status & GAP and got == list(range(got[0], got[0] + 80))


@cocotb.test()
async def a_start_while_busy_is_ignored(dut):
    b = Bench(dut)
    await b.start()
    await b.ask(30)
    await b.clocks(30)
    assert int(dut.status.value) & BUSY
    await b.ask(3)
    await b.finish(1)
    await b.clocks(60)
    assert b.beats == [30]


@cocotb.test()
async def reset_clears_everything(dut):
    """Reset with the start bit high, and in the middle of a packet: quiet afterwards, then normal."""
    b = Bench(dut)
    await b.start()
    await b.ask(30)
    await b.clocks(20)
    dut.aresetn.value = 0
    await b.clocks(4)
    dut.aresetn.value = 1
    await b.clocks(60)
    assert int(dut.status.value) == SEEN and not b.beats, "start is still high, and only that may show"
    b.packets = [[]]
    await b.ask(3)
    await b.finish(1)
    got = b.packets[0]
    assert got == list(range(got[0], got[0] + 12)), "the first packet after a reset is not clean"
