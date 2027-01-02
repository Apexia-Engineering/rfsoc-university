# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""axil_guard: two peripherals, a hole in the map, and a peripheral that never answers."""
from __future__ import annotations

from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge

import rflab

LAB = Path(__file__).resolve().parent.parent
OKAY, SLVERR, DECERR = 0, 2, 3
TIMEOUT = 32


class Peripherals:
    """Two register files behind the guard. `delay` is clocks before an answer, None is never."""

    def __init__(self, dut):
        self.dut, self.delay = dut, [1, 1]
        self.mem = [{}, {}]
        self.seen = [0, 0]                 # clocks in which a port had any VALID
        self.out = {n: [0, 0] for n in ("awready", "wready", "bvalid", "arready", "rvalid")}
        self.rdata = [0, 0]
        cocotb.start_soon(self.watch())
        for p in (0, 1):
            cocotb.start_soon(self.serve(p))

    def bit(self, name, p):
        return (int(getattr(self.dut, f"m_axil_{name}").value) >> p) & 1

    def half(self, name, p):
        """Port p's half of a bus. The other half may still be unknown."""
        s = str(getattr(self.dut, f"m_axil_{name}").value)
        n = len(s) // 2
        return int(s[:n] if p else s[n:], 2)

    def drive(self):
        for n, v in self.out.items():
            getattr(self.dut, f"m_axil_{n}").value = v[0] | v[1] << 1
        self.dut.m_axil_rdata.value = self.rdata[0] | self.rdata[1] << 32

    async def watch(self):
        while True:
            await RisingEdge(self.dut.aclk)
            for p in (0, 1):
                self.seen[p] += self.bit("awvalid", p) | self.bit("wvalid", p) | self.bit("arvalid", p)

    async def serve(self, p):
        d = self.dut
        while True:
            await FallingEdge(d.aclk)
            wr, rd = self.bit("awvalid", p) and self.bit("wvalid", p), self.bit("arvalid", p)
            if not (wr or rd) or self.delay[p] is None or not int(d.aresetn.value):
                continue
            addr = self.half("addr", p) & 0xFFF
            for _ in range(self.delay[p] - 1):
                await FallingEdge(d.aclk)
            if wr:
                self.mem[p][addr] = self.half("wdata", p)
                take, answer, ready = ("awready", "wready"), "bvalid", "bready"
            else:
                self.rdata[p] = self.mem[p].get(addr, 0)
                take, answer, ready = ("arready",), "rvalid", "rready"
            for n in take:
                self.out[n][p] = 1
            self.drive()
            await FallingEdge(d.aclk)
            for n in take:
                self.out[n][p] = 0
            self.out[answer][p] = 1
            self.drive()
            while not self.bit(ready, p):
                await FallingEdge(d.aclk)
            await FallingEdge(d.aclk)
            self.out[answer][p] = 0
            self.drive()


async def start(dut):
    for n in ("awvalid", "wvalid", "arvalid", "bready", "rready", "awaddr", "araddr", "wdata", "wstrb"):
        getattr(dut, f"s_axil_{n}").value = 0
    for n in ("awready", "wready", "bvalid", "bresp", "arready", "rvalid", "rresp", "rdata"):
        getattr(dut, f"m_axil_{n}").value = 0
    dut.aresetn.value = 0
    cocotb.start_soon(Clock(dut.aclk, 10, unit="ns").start())
    for _ in range(3):
        await FallingEdge(dut.aclk)
    dut.aresetn.value = 1
    p = Peripherals(dut)
    await FallingEdge(dut.aclk)
    return p


async def access(dut, addr, data=None, limit=4 * TIMEOUT):
    """One read, or a write if data is given. Returns (resp, rdata, clocks)."""
    d, wr = dut, data is not None
    if wr:
        d.s_axil_awaddr.value, d.s_axil_wdata.value, d.s_axil_wstrb.value = addr, data, 15
        d.s_axil_awvalid.value = d.s_axil_wvalid.value = 1
    else:
        d.s_axil_araddr.value, d.s_axil_arvalid.value = addr, 1
    taken = False
    for n in range(limit):
        await RisingEdge(d.aclk)
        ready = int((d.s_axil_awready if wr else d.s_axil_arready).value)
        valid = int((d.s_axil_bvalid if wr else d.s_axil_rvalid).value)
        if valid:
            resp = int((d.s_axil_bresp if wr else d.s_axil_rresp).value)
            got = int(d.s_axil_rdata.value)
            await FallingEdge(d.aclk)
            d.s_axil_bready.value = d.s_axil_rready.value = 0
            await FallingEdge(d.aclk)
            return resp, got, n
        await FallingEdge(d.aclk)
        if ready and not taken:
            taken = True
            d.s_axil_awvalid.value = d.s_axil_wvalid.value = d.s_axil_arvalid.value = 0
            d.s_axil_bready.value = d.s_axil_rready.value = 1
    raise AssertionError(f"no answer to 0x{addr:04X} after {limit} clocks: this access would hang the processor")


@cocotb.test()
async def both_ports_work(dut):
    await start(dut)
    for addr, data in ((0x0004, 0x11), (0x2008, 0x22), (0x3FFC, 0x33), (0x0FFC, 0x44)):
        assert (await access(dut, addr, data))[0] == OKAY
    for addr, data in ((0x0004, 0x11), (0x2008, 0x22), (0x3FFC, 0x33), (0x0FFC, 0x44)):
        resp, got, _ = await access(dut, addr)
        assert (resp, got) == (OKAY, data), f"0x{addr:04X} read 0x{got:X}"


@cocotb.test()
async def a_hole_gets_decerr(dut):
    p = await start(dut)
    for addr in (0x1000, 0x1FFC, 0x4000, 0xFFFC):
        resp, _, clocks = await access(dut, addr)
        assert resp == DECERR and clocks < 5, f"0x{addr:04X}: resp {resp} after {clocks} clocks"
        assert (await access(dut, addr, 1))[0] == DECERR
    assert p.seen == [0, 0], "a peripheral saw an access that was not meant for it"


@cocotb.test()
async def silence_becomes_slverr(dut):
    p = await start(dut)
    p.delay[1] = None                           # port 1 has lost its clock
    resp, _, clocks = await access(dut, 0x2000)
    assert resp == SLVERR, f"resp {resp}, expected SLVERR"
    assert TIMEOUT <= clocks <= TIMEOUT + 4, f"answered after {clocks} clocks, TIMEOUT is {TIMEOUT}"
    assert int(dut.blocked.value) == 0b10
    resp, _, clocks = await access(dut, 0x2004, 5)
    assert resp == SLVERR and clocks < 5, "a blocked port must answer at once"
    assert (await access(dut, 0x0010, 77))[0] == OKAY, "port 0 must keep working"
    assert (await access(dut, 0x0010))[:2] == (OKAY, 77)
    assert p.bit("arvalid", 1) == 1, "AXI does not allow ARVALID to be withdrawn"
    dut.aresetn.value = 0
    await FallingEdge(dut.aclk)
    await FallingEdge(dut.aclk)
    dut.aresetn.value = 1
    p.delay[1] = 1
    assert int(dut.blocked.value) == 0
    assert (await access(dut, 0x2000, 9))[0] == OKAY


@cocotb.test()
async def slow_is_not_silent(dut):
    p = await start(dut)
    p.delay[0] = TIMEOUT - 4
    for _ in range(3):
        assert (await access(dut, 0x0020, 1))[0] == OKAY, "a slow answer arrived in time and was refused"
    assert int(dut.blocked.value) == 0


@pytest.mark.parametrize("hdl", rflab.languages())
def test_axil_guard(hdl):
    rflab.run(LAB, hdl, ["axil_guard"], "axil_guard", "test_axil_guard", {"TIMEOUT": TIMEOUT})
