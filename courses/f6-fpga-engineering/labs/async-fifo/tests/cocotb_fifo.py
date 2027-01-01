# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""async_fifo on two unrelated clocks, with a Python queue as the reference."""
from __future__ import annotations

import os
import random
from collections import deque

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, Timer

WPER = int(os.environ.get("WPER", "10000"))      # ps
RPER = int(os.environ.get("RPER", "3254"))


async def start(dut) -> None:
    dut.wen.value = dut.ren.value = 0
    dut.wdata.value = 0
    dut.wrst.value = dut.rrst.value = 1
    cocotb.start_soon(Clock(dut.wclk, WPER, unit="ps").start())
    await Timer(731, unit="ps")
    cocotb.start_soon(Clock(dut.rclk, RPER, unit="ps").start())
    await Timer(5 * max(WPER, RPER), unit="ps")
    await FallingEdge(dut.wclk)
    dut.wrst.value = 0
    await FallingEdge(dut.rclk)
    dut.rrst.value = 0
    await Timer(5 * max(WPER, RPER), unit="ps")


class Traffic:
    """Writes and reads with random pauses, and compares every word read."""

    def __init__(self, dut, words: int, wduty: float, rduty: float, seed: int):
        self.dut, self.words, self.wduty, self.rduty = dut, words, wduty, rduty
        self.rng = random.Random(seed)
        self.queue: deque[int] = deque()
        self.wrote = self.read = self.deepest = 0
        self.saw_full = False

    async def write(self) -> None:
        d = self.dut
        while self.wrote < self.words:
            await FallingEdge(d.wclk)
            go = self.rng.random() < self.wduty
            word = self.rng.getrandbits(len(d.wdata))
            d.wen.value, d.wdata.value = int(go), word
            full = int(d.wfull.value)
            self.saw_full |= bool(full)
            if go and not full:                  # the next rising edge takes it
                self.queue.append(word)
                self.wrote += 1
                self.deepest = max(self.deepest, len(self.queue))
        await FallingEdge(d.wclk)
        d.wen.value = 0

    async def drain(self) -> None:
        d, idle = self.dut, 0
        while self.read < self.words:
            await FallingEdge(d.rclk)
            go = self.rng.random() < self.rduty
            d.ren.value = int(go)
            if int(d.rempty.value):
                idle += 1
                assert idle < 2000, f"nothing to read for 2000 cycles; {self.read} of {self.words} words arrived"
                continue
            idle = 0
            if go:
                got = int(d.rdata.value)
                assert self.queue, f"word {self.read}: read {got:#x} from a FIFO that holds nothing"
                want = self.queue.popleft()
                assert got == want, f"word {self.read}: read {got:#x}, wrote {want:#x}"
                self.read += 1
        await FallingEdge(d.rclk)                # let the last read happen
        d.ren.value = 0


@cocotb.test()
async def random_traffic(dut):
    """Busy both ways, writer faster, reader faster: every word once, in order."""
    await start(dut)
    for seed, (w, r) in enumerate([(0.9, 0.9), (1.0, 0.15), (0.3, 1.0)]):
        t = Traffic(dut, 700, w, r, seed)
        writer = cocotb.start_soon(t.write())
        await t.drain()
        await writer
        assert not t.queue


@cocotb.test()
async def fill_and_drain(dut):
    """With nobody reading, exactly 2^ADDR_BITS words fit. Then all of them come out."""
    await start(dut)
    depth = 2 ** (len(dut.wbin) - 1)
    for _ in range(3):
        accepted = 0
        for k in range(depth + 8):
            await FallingEdge(dut.wclk)
            dut.wen.value, dut.wdata.value = 1, 0x100 + k
            accepted += 1 - int(dut.wfull.value)
        await FallingEdge(dut.wclk)
        dut.wen.value = 0
        assert accepted == depth, f"took {accepted} words, holds {depth}"
        await Timer(6 * max(WPER, RPER), unit="ps")
        for k in range(depth):
            await FallingEdge(dut.rclk)
            assert not int(dut.rempty.value), f"empty after {k} words"
            assert int(dut.rdata.value) == 0x100 + k
            dut.ren.value = 1
        await FallingEdge(dut.rclk)
        dut.ren.value = 0
        await FallingEdge(dut.rclk)
        assert int(dut.rempty.value), "should be empty now"
        await Timer(6 * max(WPER, RPER), unit="ps")


@cocotb.test()
async def one_bit_at_a_time(dut):
    """What crosses may change in one bit per clock, or the far side can read a pointer that never was."""
    await start(dut)
    for clk, en, ptr in ((dut.wclk, dut.wen, dut.wgray), (dut.rclk, dut.ren, dut.rgray)):
        dut.wen.value = dut.ren.value = 1
        last = int(ptr.value)
        for _ in range(80):
            await FallingEdge(clk)
            now = int(ptr.value)
            assert bin(now ^ last).count("1") <= 1, f"{ptr._name} went from {last:05b} to {now:05b}: {bin(now ^ last).count('1')} bits at once"
            last = now
