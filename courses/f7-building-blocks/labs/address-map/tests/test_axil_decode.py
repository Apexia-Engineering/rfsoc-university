# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F7 module 9: one master, two slaves and the addresses between them."""
from __future__ import annotations

import random
from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge

import f7lab
from axi_bfm import DECERR, OKAY, RESP, SLVERR, AxiLiteMaster, reset, val

LAB = Path(__file__).resolve().parent.parent


class Slaves:
    """Two register files behind the decoder. Slave 1 answers SLVERR above its first 16 words."""

    def __init__(self, dut):
        self.dut, self.rng = dut, random.Random(5)
        self.mem: list[dict[int, int]] = [{}, {}]
        self.seen = [0, 0]
        for s in ("awready", "wready", "bvalid", "bresp", "arready", "rvalid", "rresp", "rdata"):
            getattr(dut, f"m_axil_{s}").value = 0
        cocotb.start_soon(self._run())

    async def _run(self) -> None:
        d = self.dut
        aw, w = [None, None], [None, None]
        b, r = [None, None], [None, None]
        while True:
            await RisingEdge(d.aclk)
            awr, wr, arr = val(d.m_axil_awready), val(d.m_axil_wready), val(d.m_axil_arready)
            for i in (0, 1):
                if val(d.m_axil_awvalid) >> i & awr >> i & 1:
                    aw[i] = val(d.m_axil_awaddr)
                    self.seen[i] += 1
                if val(d.m_axil_wvalid) >> i & wr >> i & 1:
                    w[i] = val(d.m_axil_wdata)
                if b[i] is not None and val(d.m_axil_bvalid) >> i & val(d.m_axil_bready) >> i & 1:
                    b[i] = None
                if r[i] is not None and val(d.m_axil_rvalid) >> i & val(d.m_axil_rready) >> i & 1:
                    r[i] = None
                if aw[i] is not None and w[i] is not None and b[i] is None:
                    off = aw[i] & 0xFFF
                    b[i] = SLVERR if i == 1 and off >= 64 else OKAY
                    if b[i] == OKAY:
                        self.mem[i][off] = w[i]
                    aw[i] = w[i] = None
                if val(d.m_axil_arvalid) >> i & arr >> i & 1:
                    off = val(d.m_axil_araddr) & 0xFFF
                    self.seen[i] += 1
                    r[i] = (0, SLVERR) if i == 1 and off >= 64 else (self.mem[i].get(off, 0), OKAY)
            d.m_axil_awready.value = self.rng.randrange(4)
            d.m_axil_wready.value = self.rng.randrange(4)
            d.m_axil_arready.value = self.rng.randrange(4)
            d.m_axil_bvalid.value = sum((b[i] is not None) << i for i in (0, 1))
            d.m_axil_bresp.value = sum((b[i] or 0) << 2 * i for i in (0, 1))
            d.m_axil_rvalid.value = sum((r[i] is not None) << i for i in (0, 1))
            d.m_axil_rdata.value = sum((r[i] or (0, 0))[0] << 32 * i for i in (0, 1))
            d.m_axil_rresp.value = sum((r[i] or (0, 0))[1] << 2 * i for i in (0, 1))


async def start(dut) -> tuple[AxiLiteMaster, Slaves]:
    cocotb.start_soon(Clock(dut.aclk, 10, unit="ns").start())
    bus, slaves = AxiLiteMaster(dut, "s_axil", dut.aclk), Slaves(dut)
    await reset(dut)
    return bus, slaves


@cocotb.test()
async def each_range_reaches_its_slave(dut):
    bus, slaves = await start(dut)
    await bus.poke(0x0010, 0x1111)
    await bus.poke(0x1010, 0x2222)
    assert await bus.peek(0x0010) == 0x1111
    assert await bus.peek(0x1010) == 0x2222
    assert slaves.seen == [2, 2], f"slaves 0 and 1 saw {slaves.seen} transactions, expected 2 each"


@cocotb.test()
async def first_and_last_word_of_a_range(dut):
    """Off-by-one errors in a decoder live at the edges."""
    bus, slaves = await start(dut)
    for addr, n in ((0x0000, 0), (0x0FFC, 0), (0x1000, 1)):
        await bus.poke(addr, addr + 7)
        assert slaves.mem[n].get(addr & 0xFFF) == addr + 7, f"0x{addr:04X} did not reach slave {n}"


@cocotb.test()
async def the_slaves_own_error_comes_back(dut):
    """Inside a range, the slave decides. Its SLVERR must arrive as SLVERR."""
    bus, _ = await start(dut)
    assert await bus.write(0x1100, 1) == SLVERR
    assert (await bus.read(0x1100))[1] == SLVERR


@cocotb.test()
async def a_hole_gets_an_answer(dut):
    """Nobody owns 0x2000. The master must still get an answer, or the processor stops here."""
    bus, slaves = await start(dut)
    data, resp = await bus.read(0x2000)
    assert resp == DECERR, f"a read of 0x2000 answered {RESP[resp]}, expected DECERR"
    assert data == 0
    resp = await bus.write(0x2000, 5)
    assert resp == DECERR, f"a write to 0x2000 answered {RESP[resp]}, expected DECERR"
    assert slaves.seen == [0, 0], "a slave saw a transaction that was not for it"
    await bus.poke(0x0004, 9)  # and life goes on
    assert await bus.peek(0x0004) == 9


@cocotb.test()
async def random_traffic(dut):
    bus, _ = await start(dut)
    rng = random.Random(9)
    model: dict[int, int] = {}
    for _ in range(300):
        addr = rng.choice([0x0000, 0x0020, 0x0FFC, 0x1000, 0x103C, 0x1040, 0x2000, 0xF000])
        want = DECERR if addr >= 0x2000 else SLVERR if addr == 0x1040 else OKAY
        if rng.random() < 0.5:
            data = rng.getrandbits(32)
            assert await bus.write(addr, data, aw_delay=rng.randrange(3), w_delay=rng.randrange(3)) == want
            if want == OKAY:
                model[addr] = data
        else:
            assert await bus.read(addr, rng.randrange(3)) == (model.get(addr, 0) if want == OKAY else 0, want)


@pytest.mark.parametrize("hdl", f7lab.languages())
def test_axil_decode(hdl: str) -> None:
    f7lab.run(LAB, hdl, ["axil_decode"], "axil_decode", "test_axil_decode")
