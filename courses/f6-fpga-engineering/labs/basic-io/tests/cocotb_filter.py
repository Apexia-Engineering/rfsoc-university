# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""input_filter against a button that bounces. One tick every 10 clocks stands for one every millisecond."""
from __future__ import annotations

import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, Timer

TICK = 10


async def start(dut):
    dut.pin.value = 0
    dut.tick.value = 0
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    seen = {"rise": 0, "changes": 0}

    async def ticks():
        last = 0
        k = 0
        while True:
            await FallingEdge(dut.clk)
            k += 1
            dut.tick.value = int(k % TICK == 0)
            seen["rise"] += int(dut.rise.value)
            q = int(dut.q.value)
            seen["changes"] += q != last
            last = q

    cocotb.start_soon(ticks())
    await Timer(1, unit="us")
    return seen


async def bounce(dut, rng, level: int, ticks: float) -> None:
    """The contact rattles at random times for `ticks` ticks, then settles."""
    left = ticks * TICK * 10.0
    while left > 0:
        t = rng.uniform(5, 250)
        dut.pin.value = rng.randrange(2)
        await Timer(round(t * 1000), unit="ps")
        left -= t
    dut.pin.value = level


@cocotb.test()
async def one_press_is_one_press(dut):
    """20 presses that bounce for 5 ticks at each end: 20 rises, 40 changes."""
    rng = random.Random(3)
    seen = await start(dut)
    for _ in range(20):
        await bounce(dut, rng, 1, 5)
        await Timer(3, unit="us")
        assert int(dut.q.value) == 1, "the button has been down for 30 ticks"
        await bounce(dut, rng, 0, 5)
        await Timer(3, unit="us")
        assert int(dut.q.value) == 0
    print(f"20 presses: {seen['rise']} rises, {seen['changes']} changes of q", flush=True)
    assert seen == {"rise": 20, "changes": 40}, f"20 presses gave {seen['rise']} rises"


@cocotb.test()
async def short_spikes_are_ignored(dut):
    """Spikes of up to 7 ticks do nothing. A level of 9 ticks gets through."""
    rng = random.Random(4)
    seen = await start(dut)
    for _ in range(30):
        dut.pin.value = 1
        await Timer(round(rng.uniform(1, 7 * TICK * 10 - 5) * 1000), unit="ps")
        dut.pin.value = 0
        await Timer(round(rng.uniform(1000, 1500) * 1000), unit="ps")
    assert seen["rise"] == 0, f"{seen['rise']} spikes got through"
    dut.pin.value = 1
    await Timer(9 * TICK * 10, unit="ns")
    assert int(dut.q.value) == 1


@cocotb.test()
async def the_pin_goes_through_two_flip_flops_first(dut):
    """Random levels cannot show a missing synchronizer. Its delay can: a change one clock before a look comes too late for it."""
    await start(dut)
    while not int(dut.tick.value):
        await FallingEdge(dut.clk)
    for _ in range(TICK - 1):
        await FallingEdge(dut.clk)
    dut.pin.value = 1                             # the next rising edge is the last one before a look
    for _ in range(7 * TICK + 2):
        await FallingEdge(dut.clk)
    assert int(dut.q.value) == 0, "the filter saw the pin one clock after it changed: where are the two synchronizer flip-flops?"
    for _ in range(2 * TICK):
        await FallingEdge(dut.clk)
    assert int(dut.q.value) == 1
