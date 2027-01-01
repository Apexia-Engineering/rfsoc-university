# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F7 module 8: an AXI4-Lite register block, driven the ways real masters drive one."""
from __future__ import annotations

import random
from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge

import f7lab
from axi_bfm import OKAY, RESP, SLVERR, AxiLiteMaster, reset

LAB = Path(__file__).resolve().parent.parent
ID, CTRL, LEN, STATUS, COUNT = 0x00, 0x04, 0x08, 0x0C, 0x10


async def start(dut) -> AxiLiteMaster:
    cocotb.start_soon(Clock(dut.aclk, 10, unit="ns").start())
    dut.event_in.value = 0
    dut.count_in.value = 0
    bus = AxiLiteMaster(dut, "s_axil", dut.aclk)
    await reset(dut)
    return bus


@cocotb.test()
async def reads_the_id(dut):
    """The first thing to do with any new block: read a register whose value you know."""
    bus = await start(dut)
    got = await bus.peek(ID)
    assert got == 0x46375247, f"ID reads 0x{got:08X}, expected 0x46375247"


@cocotb.test()
async def writes_then_reads_back(dut):
    bus = await start(dut)
    await bus.poke(CTRL, 0x12345678)
    await bus.poke(LEN, 256)
    assert await bus.peek(CTRL) == 0x12345678
    assert await bus.peek(LEN) == 256
    assert int(dut.ctrl.value) == 0x12345678, "the register reads back, but the ctrl output does not follow it"


@cocotb.test()
async def address_and_data_in_any_order(dut):
    """A master may send the address first, the data first, or both together."""
    bus = await start(dut)
    for n, (aw, w) in enumerate([(0, 0), (0, 7), (7, 0), (1, 0), (0, 1)]):
        want = 0xA0000000 + n
        resp = await bus.write(CTRL, want, aw_delay=aw, w_delay=w)
        assert resp == OKAY
        got = await bus.peek(CTRL)
        assert got == want, f"address {aw} and data {w} clocks late: CTRL reads 0x{got:08X}, expected 0x{want:08X}"


@cocotb.test()
async def byte_strobes(dut):
    """A processor that writes one byte of a word sends the whole word with one strobe set."""
    bus = await start(dut)
    await bus.poke(CTRL, 0x11223344)
    await bus.write(CTRL, 0xAABBCCDD, strb=0b0010)
    got = await bus.peek(CTRL)
    assert got == 0x1122CC44, f"wstrb = 0010 left 0x{got:08X}, expected 0x1122CC44"


@cocotb.test()
async def holds_the_response(dut):
    """The response stays until the master takes it, and the next write waits its turn."""
    bus = await start(dut)
    assert await bus.write(CTRL, 1, b_delay=6) == OKAY
    assert await bus.write(CTRL, 2) == OKAY
    assert await bus.peek(CTRL) == 2


@cocotb.test()
async def unknown_address(dut):
    bus = await start(dut)
    await bus.poke(CTRL, 5)
    resp = await bus.write(0x40, 99)
    assert resp == SLVERR, f"a write to 0x40 answered {RESP[resp]}, expected SLVERR"
    data, resp = await bus.read(0x40)
    assert (data, resp) == (0, SLVERR)
    assert await bus.peek(CTRL) == 5


@cocotb.test()
async def sticky_status(dut):
    """Events stick until software writes a 1, and one that lands on the clear is kept."""
    bus = await start(dut)
    dut.event_in.value = 0b0101
    await RisingEdge(dut.aclk)
    dut.event_in.value = 0
    await RisingEdge(dut.aclk)
    assert await bus.peek(STATUS) == 0b0101
    await bus.poke(STATUS, 0b0001)
    assert await bus.peek(STATUS) == 0b0100, "writing 1 to bit 0 must clear bit 0 and only bit 0"
    dut.event_in.value = 0b0100  # held high across the clear
    await bus.poke(STATUS, 0b0100)
    dut.event_in.value = 0
    await RisingEdge(dut.aclk)
    assert await bus.peek(STATUS) == 0b0100, "an event in the same clock as its clear was lost"


@cocotb.test()
async def random_traffic(dut):
    """300 random reads and writes against a Python model."""
    bus = await start(dut)
    rng = random.Random(8)
    model = {CTRL: 0, LEN: 0}
    for _ in range(300):
        addr = rng.choice([CTRL, LEN])
        if rng.random() < 0.6:
            data, strb = rng.getrandbits(32), rng.randrange(16)
            await bus.write(addr, data, strb, rng.randrange(3), rng.randrange(3), rng.randrange(3))
            for i in range(4):
                if strb >> i & 1:
                    model[addr] = model[addr] & ~(0xFF << 8 * i) | data & 0xFF << 8 * i
        else:
            data, resp = await bus.read(addr, r_delay=rng.randrange(3))
            assert (data, resp) == (model[addr], OKAY), f"0x{addr:02X} reads 0x{data:08X}, expected 0x{model[addr]:08X}"


@pytest.mark.parametrize("hdl", f7lab.languages())
def test_axil_regs(hdl: str) -> None:
    f7lab.run(LAB, hdl, ["axil_regs"], "axil_regs", "test_axil_regs")
