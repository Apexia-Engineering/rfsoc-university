# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F7 module 12: an interrupt that a slow, busy processor cannot miss."""
from __future__ import annotations

import random
from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge

import f7lab
from axi_bfm import AxiLiteMaster, reset, val

LAB = Path(__file__).resolve().parent.parent
PENDING, ENABLE = 0x00, 0x04


async def start(dut) -> AxiLiteMaster:
    cocotb.start_soon(Clock(dut.aclk, 10, unit="ns").start())
    dut.event_in.value = 0
    bus = AxiLiteMaster(dut, "s_axil", dut.aclk)
    await reset(dut)
    return bus


async def pulse(dut, bits: int, clocks: int = 1) -> None:
    dut.event_in.value = bits
    for _ in range(clocks):
        await RisingEdge(dut.aclk)
    dut.event_in.value = 0
    await RisingEdge(dut.aclk)


async def wait(dut, clocks: int) -> None:
    for _ in range(clocks):
        await RisingEdge(dut.aclk)


@cocotb.test()
async def one_pulse_is_held(dut):
    """A pulse of one clock must still be visible long after it is gone."""
    bus = await start(dut)
    await bus.poke(ENABLE, 0b1111)
    await pulse(dut, 0b0100)
    await wait(dut, 200)
    assert val(dut.irq) == 1, "irq is low again: a processor that looks 200 clocks later sees nothing"
    assert await bus.peek(PENDING) == 0b0100


@cocotb.test()
async def write_one_to_clear(dut):
    bus = await start(dut)
    await bus.poke(ENABLE, 0b1111)
    await pulse(dut, 0b0011)
    await bus.poke(PENDING, 0b0001)
    assert await bus.peek(PENDING) == 0b0010, "writing 1 to bit 0 must clear bit 0 and leave bit 1"
    assert val(dut.irq) == 1, "bit 1 is still pending, so irq must stay high"
    await bus.poke(PENDING, 0b0010)
    await wait(dut, 2)
    assert val(dut.irq) == 0


@cocotb.test()
async def masked_events_wait(dut):
    """A disabled event does not interrupt, but it is not forgotten either."""
    bus = await start(dut)
    await pulse(dut, 0b1000)
    await wait(dut, 3)
    assert val(dut.irq) == 0
    assert await bus.peek(PENDING) == 0b1000
    await bus.poke(ENABLE, 0b1000)
    await wait(dut, 2)
    assert val(dut.irq) == 1


@cocotb.test()
async def a_level_counts_once(dut):
    """An event input that stays high is one event. Clearing it must not bring it back."""
    bus = await start(dut)
    await bus.poke(ENABLE, 1)
    dut.event_in.value = 1
    await wait(dut, 5)
    await bus.poke(PENDING, 1)
    await wait(dut, 5)
    assert await bus.peek(PENDING) == 0


@cocotb.test()
async def an_event_on_the_clear_survives(dut):
    """Move an event across a clear, one clock at a time. One that lands with it must be kept."""
    bus = await start(dut)
    await bus.poke(ENABLE, 1)
    kept = {}
    for offset in range(1, 8):
        await pulse(dut, 1)
        write = cocotb.start_soon(bus.write(PENDING, 1, aw_delay=3, w_delay=3))
        cleared = None  # the edge on which the clear took effect: bvalid shows up one edge later
        for edge in range(14):
            dut.event_in.value = int(edge == offset)
            await RisingEdge(dut.aclk)
            if cleared is None and val(dut.s_axil_bvalid):
                cleared = edge - 1
        await write
        kept[offset - cleared] = await bus.peek(PENDING)
        await bus.poke(PENDING, 1)
    assert 0 in kept and min(kept) < 0 < max(kept), f"the sweep missed the clear: {kept}"
    assert kept[0] == 1, "an event in the same clock as the clear was lost"
    assert all(v == 1 for k, v in kept.items() if k > 0), "an event after the clear was lost"


@cocotb.test()
async def handler_does_all_the_work(dut):
    """A handler that clears first and then does the work misses nothing, however events fall."""
    bus = await start(dut)
    await bus.poke(ENABLE, 1)
    rng = random.Random(12)
    made = done = quiet = 0

    async def source() -> None:
        nonlocal made
        for _ in range(400):
            made += 1  # one more item of work, and a pulse to say so
            dut.event_in.value = 1
            await RisingEdge(dut.aclk)
            dut.event_in.value = 0
            await wait(dut, rng.randrange(1, 12))

    task = cocotb.start_soon(source())
    while quiet < 50:
        if val(dut.irq):
            quiet = 0
            await bus.poke(PENDING, await bus.peek(PENDING))  # clear, then work
            done = made
            await wait(dut, rng.randrange(1, 20))
        else:
            quiet += task.done()
            await RisingEdge(dut.aclk)
    assert done == made, f"{made - done} items of work were never picked up"


@pytest.mark.parametrize("hdl", f7lab.languages())
def test_irq_ctrl(hdl: str) -> None:
    f7lab.run(LAB, hdl, ["../stream-dma/rtl/axil_bus", "irq_ctrl"], "irq_ctrl", "test_irq_ctrl")
