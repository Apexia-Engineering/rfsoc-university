# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F7 module 11: an AXI4 burst memory, and what latency does to its bandwidth."""
from __future__ import annotations

import random
from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock

import f7lab
from axi_bfm import OKAY, RESP, SLVERR, AxiMaster, reset

LAB = Path(__file__).resolve().parent.parent


async def start(dut) -> AxiMaster:
    cocotb.start_soon(Clock(dut.aclk, 10, unit="ns").start())
    m = AxiMaster(dut, "s_axi", dut.aclk, limit=600)
    await reset(dut)
    return m


def words(n: int, seed: int = 0) -> list[int]:
    rng = random.Random(seed)
    return [rng.getrandbits(64) for _ in range(n)]


@cocotb.test()
async def sixteen_beats(dut):
    """AWLEN = 15 means 16 beats, and every one of them must land."""
    m = await start(dut)
    data = words(16)
    assert await m.write(0x100, data) == OKAY
    got, resp = await m.read(0x100, 16)
    assert resp == OKAY and got == data


@cocotb.test()
async def every_length(dut):
    """1 beat is the shortest burst and 256 the longest."""
    m = await start(dut)
    for n in (1, 2, 3, 15, 17, 256):
        data = words(n, seed=n)
        assert await m.write(0x800, data) == OKAY
        got, resp = await m.read(0x800, n)
        assert (got, resp) == (data, OKAY), f"{n} beats: wrong data"


@cocotb.test()
async def byte_strobes(dut):
    """A write with wstrb = 0x0F may change only the lower four bytes."""
    m = await start(dut)
    await m.write(0x200, [0x1111111111111111])
    await m.write(0x200, [0x2222222222222222], strb=0x0F)
    got, _ = await m.read(0x200, 1)
    assert got[0] == 0x1111111122222222, f"read 0x{got[0]:016X}, expected 0x1111111122222222"


@cocotb.test()
async def past_the_end(dut):
    m = await start(dut)
    await m.write(0x0, [7])
    resp = await m.write(1 << 20, [99])
    assert resp == SLVERR, f"a write past the end answered {RESP[resp]}"
    _, resp = await m.read(1 << 20, 4)
    assert resp == SLVERR
    got, _ = await m.read(0x0, 1)
    assert got == [7], "a write past the end wrapped round and changed address 0"


@cocotb.test()
async def reader_that_stalls(dut):
    """rready goes up and down at random. No beat may be lost or repeated."""
    m = await start(dut)
    data = words(256, seed=9)
    await m.write(0x0, data)
    out = await m.read_many([0x0, 0x400], 128, in_flight=2, stall=0.5)
    assert out[0][0] + out[1][0] == data


@cocotb.test()
async def reads_in_flight(dut):
    """16-beat bursts from a memory 32 clocks away. Asking ahead hides the distance."""
    m = await start(dut)
    share = {}
    for k in (1, 2, 4):
        out = await m.read_many([128 * i for i in range(32)], 16, in_flight=k)
        share[k] = 32 * 16 / (out[-1][2] - out[0][2] + 16)
        dut._log.info(f"{k} read(s) in flight: {100 * share[k]:.1f} % of the bus")
    assert share[1] < 0.4
    assert 1.8 < share[2] / share[1] < 2.2, "two in flight should double the bandwidth"
    assert share[4] > 0.95


@pytest.mark.parametrize("hdl", f7lab.languages())
def test_axi_mem(hdl: str) -> None:
    f7lab.run(LAB, hdl, ["axi_mem"], "axi_mem", "test_axi_mem", parameters={"LATENCY": 32})
