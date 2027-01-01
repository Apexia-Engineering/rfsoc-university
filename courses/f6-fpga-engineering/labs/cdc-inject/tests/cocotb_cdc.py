# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Drives the module 9 crossings on two unrelated clocks and counts what goes wrong.

The clocks: 100 MHz (10 ns) and 307.3 MHz (3.254 ns). Their edges slide past
each other, so every relative phase comes up again and again.
"""
from __future__ import annotations

import os
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge, Timer
from cocotb.utils import get_sim_time

SLOW_PS = 10_000
FAST_PS = 3_254
WINDOW_PS = int(os.environ.get("WINDOW_PS", "0"))
STAGES = 2


def say(text: str) -> None:
    """Print a result, and keep it for `make numbers`."""
    print(text, flush=True)
    if os.environ.get("F6_NUMBERS"):
        with open(os.environ["F6_NUMBERS"], "a", encoding="utf-8") as f:
            f.write(text + "\n")


async def count_bad_samples(dut, samples: int) -> tuple[int, int]:
    """Compare every dst_count with the value the source held when it was captured.

    While the source changes within WINDOW_PS of the capturing edge, both the
    old and the new value are right. Anything else is a number that was never there.
    """
    cocotb.start_soon(Clock(dut.src_clk, SLOW_PS, unit="ps").start())
    await Timer(1_234, unit="ps")
    cocotb.start_soon(Clock(dut.dst_clk, FAST_PS, unit="ps").start())
    mask = (1 << len(dut.dst_count)) - 1
    changed_at = 0

    async def watch() -> None:
        nonlocal changed_at
        while True:
            await RisingEdge(dut.src_clk)
            changed_at = get_sim_time("ps")

    cocotb.start_soon(watch())
    await Timer(5 * SLOW_PS, unit="ps")
    allowed: list[set[int]] = []
    bad = 0
    for k in range(samples + STAGES):
        await RisingEdge(dut.dst_clk)
        now = get_sim_time("ps")
        await FallingEdge(dut.dst_clk)          # everything near this edge has happened by now
        count = int(dut.src_count.value)
        since = now - changed_at                # negative when the source changed just after the edge
        ok = {count}
        if -WINDOW_PS <= since <= WINDOW_PS:
            ok = {count, (count - 1) & mask}
        elif since < 0:
            ok = {(count - 1) & mask}
        allowed.append(ok)
        if len(allowed) >= STAGES and k >= STAGES:
            bad += int(dut.dst_count.value) not in allowed[-STAGES]
    return bad, samples


@cocotb.test()
async def bus(dut):
    """A counter crosses. BAD_MIN and BAD_MAX say how many wrong samples to expect."""
    n = int(os.environ.get("SAMPLES", "8000"))
    bad, n = await count_bad_samples(dut, n)
    say(f"{os.environ.get('LABEL', 'bus'):12} window {WINDOW_PS:3d} ps: {bad:5d} wrong values in {n} samples ({100 * (1 - bad / n):.2f} % right)")
    lo, hi = float(os.environ.get("BAD_MIN", "0")), float(os.environ.get("BAD_MAX", "0"))
    assert lo <= bad / n <= hi, f"{bad} of {n} captured values never existed on the source side"


@cocotb.test()
async def pulses(dut):
    """300 one-cycle pulses in the fast domain must arrive as 300 pulses at 100 MHz."""
    rng = random.Random(9)
    dut.src_pulse.value = 0
    cocotb.start_soon(Clock(dut.src_clk, FAST_PS, unit="ps").start())
    await Timer(777, unit="ps")
    cocotb.start_soon(Clock(dut.dst_clk, SLOW_PS, unit="ps").start())
    got = 0

    async def listen() -> None:
        nonlocal got
        while True:
            await RisingEdge(dut.dst_clk)
            await ReadOnly()
            await Timer(WINDOW_PS + 1, unit="ps")
            got += int(dut.dst_pulse.value)

    cocotb.start_soon(listen())
    sent = 300
    for _ in range(sent):
        await FallingEdge(dut.src_clk)
        dut.src_pulse.value = 1
        await FallingEdge(dut.src_clk)
        dut.src_pulse.value = 0
        for _ in range(rng.randrange(8, 14)):
            await FallingEdge(dut.src_clk)
    await Timer(10 * SLOW_PS, unit="ps")
    say(f"{os.environ.get('LABEL', 'pulse'):12} window {WINDOW_PS:3d} ps: {got} of {sent} pulses arrived")
    assert got == sent, f"{got} of {sent} pulses arrived"


@cocotb.test()
async def words(dut):
    """Random words through the request and acknowledge crossing, in order, none changed.

    Each word must also have stood still for two dst_clk periods when it is taken: that
    is what the synchronizer on the request buys, and no wrong word would show its absence.
    """
    rng = random.Random(10)
    src_ps, dst_ps = (SLOW_PS, FAST_PS) if os.environ.get("TOWARDS", "fast") == "fast" else (FAST_PS, SLOW_PS)
    dut.src_valid.value = 0
    dut.src_data.value = 0
    cocotb.start_soon(Clock(dut.src_clk, src_ps, unit="ps").start())
    await Timer(1_111, unit="ps")
    cocotb.start_soon(Clock(dut.dst_clk, dst_ps, unit="ps").start())
    sent, got, left = [], [], []

    async def listen() -> None:
        while True:
            await FallingEdge(dut.dst_clk)
            if int(dut.dst_valid.value):
                got.append(int(dut.dst_data.value))
                assert len(got) <= len(left), "a word arrived that nobody sent"
                still = get_sim_time("ps") - left[len(got) - 1]
                assert still > 2 * dst_ps, f"word {len(got) - 1} was taken {still} ps after it was put down: too early to trust it"

    cocotb.start_soon(listen())
    dut.src_valid.value = 1
    await FallingEdge(dut.src_clk)
    start = get_sim_time("ps")
    while len(sent) < 500:
        word = rng.getrandbits(len(dut.src_data))
        dut.src_data.value = word
        while not int(dut.src_ready.value):     # ready now means the next edge takes the word
            await FallingEdge(dut.src_clk)
        sent.append(word)
        left.append(get_sim_time("ps") + src_ps / 2)
        await FallingEdge(dut.src_clk)
    per_word = (get_sim_time("ps") - start) / len(sent) / 1000
    dut.src_valid.value = 0
    await Timer(10 * SLOW_PS, unit="ps")
    wrong = sum(a != b for a, b in zip(sent, got)) + abs(len(sent) - len(got))
    if src_ps == SLOW_PS:                       # the direction the lesson prints
        say(f"{'word_cross':12} window {WINDOW_PS:3d} ps: {wrong} of {len(sent)} words wrong, {per_word:.1f} ns per word")
    assert sent == got
