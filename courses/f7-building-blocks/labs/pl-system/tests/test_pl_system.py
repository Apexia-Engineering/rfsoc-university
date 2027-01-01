# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F7 module 16: the whole system, driven by your driver, with the faults that real systems have."""
from __future__ import annotations

import os
import random
import sys
from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge

import f7lab
from axi_bfm import DECERR, OKAY, AxiLiteMaster, AxiMaster, reset

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB / ("solution" if os.environ.get("F7_SRC") == "solution" else "sw")))

import driver  # noqa: E402

# Where the blocks come from: the reference answers, or your own with `make test PARTS=rtl`.
PARTS = os.environ.get("F7_PARTS", "solution")
BLOCKS = [
    f"../address-map/{PARTS}/axil_decode",
    f"../axil-regs/{PARTS}/axil_regs",
    f"../skid-buffer/{PARTS}/axis_skid",
    "../stream-dma/rtl/axil_bus",
    f"../stream-dma/{PARTS}/s2mm_dma",
    f"../axi-memory/{PARTS}/axi_mem",
    "sample_gen",
    "axis_fifo",
    "pl_system",
]


class System:
    def __init__(self, dut):
        self.dut = dut
        self.bus = AxiLiteMaster(dut, "s_axil", dut.aclk)
        self.ram = AxiMaster(dut, "s_axi", dut.aclk, write=False)
        self.busy = 0.0  # the share of clocks in which somebody else has the memory

    async def memory_traffic(self) -> None:
        rng = random.Random(16)
        while True:
            self.dut.mem_busy.value = int(rng.random() < self.busy)
            await RisingEdge(self.dut.aclk)

    async def samples(self, addr: int, nbytes: int) -> list[int]:
        """Read the buffer back in bursts of up to 256 beats, oldest sample first."""
        out: list[int] = []
        for at in range(addr, addr + nbytes, 2048):
            words, resp = await self.ram.read(at, min(2048, addr + nbytes - at) // 8)
            assert resp == OKAY
            out += [w >> 16 * i & 0xFFFF for w in words for i in range(4)]
        return out


async def start(dut) -> System:
    cocotb.start_soon(Clock(dut.aclk, 10, unit="ns").start())
    dut.mem_busy.value = 0
    s = System(dut)
    await reset(dut)
    cocotb.start_soon(s.memory_traffic())
    return s


@cocotb.test()
async def first_contact(dut):
    """Before anything else: does each block answer, and does a hole answer with an error?"""
    s = await start(dut)
    assert await s.bus.peek(0x0000) == 0x46375247
    assert await s.bus.peek(driver.DMASR) == driver.HALTED, "after reset the DMA is halted, and nothing else"
    assert (await s.bus.read(0x2000))[1] == DECERR


@cocotb.test()
async def one_capture(dut):
    """1,024 samples, one beat per clock, no memory traffic."""
    s = await start(dut)
    got = await driver.capture(s.bus, addr=0x1000, size=2048, beats=256)
    assert got == driver.Capture(nbytes=2048, dropped=0), f"{got}"
    x = await s.samples(0x1000, 2048)
    assert x == list(range(1024)), f"the samples are not 0 to 1023; the first gap is at {driver.first_gap(x)}"


@cocotb.test()
async def many_captures(dut):
    """Six captures of different lengths into different places. Each must start at sample 0, also
    the first one, although somebody has left the source running."""
    s = await start(dut)
    await s.bus.poke(driver.CTRL, 1)
    for _ in range(200):
        await RisingEdge(dut.aclk)
    rng = random.Random(3)
    for k in range(6):
        beats, addr, gap = rng.randrange(1, 250) if k else 200, rng.randrange(0, 0x4000) & ~7, rng.choice([0, 0, 1, 5])
        got = await driver.capture(s.bus, addr, size=8 * beats + 64, beats=beats, gap=gap)
        assert got == driver.Capture(nbytes=8 * beats, dropped=0), f"{got} for {beats} beats"
        x = await s.samples(addr, 8 * beats)
        assert x == list(range(4 * beats)), f"{beats} beats at 0x{addr:X}: first sample {x[0]}, first gap {driver.first_gap(x)}"


@cocotb.test()
async def no_tlast(dut):
    """LEN = 0 means no TLAST. The driver must give up with a message, and work again afterwards."""
    s = await start(dut)
    with pytest.raises(driver.CaptureError, match="timeout.*DMASR"):
        await driver.capture(s.bus, 0x0, size=0x7000, beats=0, gap=255, polls=100)
    assert (await driver.capture(s.bus, 0x0, size=512, beats=64)).nbytes == 512


@cocotb.test()
async def buffer_too_small(dut):
    s = await start(dut)
    with pytest.raises(driver.CaptureError, match="internal"):
        await driver.capture(s.bus, 0x0, size=512, beats=100)
    assert (await driver.capture(s.bus, 0x0, size=512, beats=64)).nbytes == 512


@cocotb.test()
async def address_outside_the_memory(dut):
    """The memory is 32 KB. Behind it there is nothing, and the memory says so with SLVERR."""
    s = await start(dut)
    with pytest.raises(driver.CaptureError, match="slave"):
        await driver.capture(s.bus, 0x10000, size=512, beats=64)


@cocotb.test()
async def a_memory_that_is_too_busy(dut):
    """Others take half of the memory's clocks, and the source needs all of them. Samples are lost.

    The DMA sees nothing wrong: it counts every byte and reports Idle. Only the drop counter and
    the samples themselves tell.
    """
    s = await start(dut)
    s.busy = 0.5
    got = await driver.capture(s.bus, 0x0, size=8192, beats=1024)
    assert got.nbytes == 8192, "the DMA should still report a full packet"
    assert got.dropped > 200, f"{got.dropped} beats dropped: with half the memory gone, about every second one must be"
    x = await s.samples(0x0, 8192)
    at = driver.first_gap(x)
    assert at is not None, "beats were dropped, so the samples must have a gap"
    dut._log.info(f"{got.dropped} beats dropped, first gap at sample {at}: {x[at - 1]} is followed by {x[at]}")
    s.busy = 0.0
    got = await driver.capture(s.bus, 0x0, size=512, beats=64)
    assert got.dropped == 0, f"{got.dropped} beats dropped: those belong to the capture before this one"
    assert await s.bus.peek(driver.STATUS) & 1 == 0, "the sticky overflow flag still shows the capture before this one"


@cocotb.test()
async def the_same_memory_and_a_slower_source(dut):
    """The same busy memory, and a source that needs a third of it. Nothing is lost."""
    s = await start(dut)
    s.busy = 0.5
    got = await driver.capture(s.bus, 0x0, size=8192, beats=1024, gap=2)
    assert got.dropped == 0, f"{got.dropped} beats dropped"
    assert driver.first_gap(await s.samples(0x0, 8192)) is None


@pytest.mark.parametrize("hdl", f7lab.languages())
def test_pl_system(hdl: str) -> None:
    f7lab.run(LAB, hdl, BLOCKS, "pl_system", "test_pl_system")
