# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F7 module 10: a stream-to-memory DMA, programmed the way PG021 programs AMD's AXI DMA."""
from __future__ import annotations

import random
from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge

import f7lab
from axi_bfm import AxiLiteMaster, AxiStreamSource, AxiWriteMemory, reset

LAB = Path(__file__).resolve().parent.parent
DMACR, DMASR, DA, LENGTH = 0x30, 0x34, 0x48, 0x58
RS, RESET, IOC_EN, ERR_EN = 1 << 0, 1 << 2, 1 << 12, 1 << 14
HALTED, IDLE, INT_ERR, SLV_ERR, DEC_ERR, IOC_IRQ, ERR_IRQ = 1, 2, 16, 32, 64, 1 << 12, 1 << 14


class Bench:
    """The DMA with a processor, a stream source and a memory around it."""

    def __init__(self, dut):
        self.dut = dut
        self.cpu = AxiLiteMaster(dut, "s_axil", dut.aclk)
        self.stream = AxiStreamSource(dut, "s_axis", dut.aclk)
        self.ram = AxiWriteMemory(dut, "m_axi", dut.aclk, size=1 << 16)

    async def arm(self, addr: int, nbytes: int, enables: int = 0) -> None:
        """PG021's sequence: run, then the address, then the length, which starts the transfer."""
        await self.cpu.poke(DMACR, RS | enables)
        await self.cpu.poke(DA, addr)
        await self.cpu.poke(LENGTH, nbytes)

    async def status_after(self, clocks: int = 2000, until: int = IDLE | HALTED) -> int:
        """Poll DMASR until one of the bits in `until` is set, or the clocks run out."""
        for _ in range(clocks // 8):
            s = await self.cpu.peek(DMASR)
            if s & until:
                return s
            for _ in range(4):
                await RisingEdge(self.dut.aclk)
        return s


async def start(dut) -> Bench:
    cocotb.start_soon(Clock(dut.aclk, 10, unit="ns").start())
    bench = Bench(dut)
    await reset(dut)
    return bench


def packet(beats: int, seed: int = 0) -> list[int]:
    rng = random.Random(seed)
    return [rng.getrandbits(64) for _ in range(beats)]


def as_bytes(beats: list[int]) -> bytes:
    return b"".join(b.to_bytes(8, "little") for b in beats)


def check_memory(ram: AxiWriteMemory, addr: int, beats: list[int], where: str = "the buffer") -> None:
    """Compare memory with what was sent, and say where the first difference is."""
    want = as_bytes(beats)
    got = bytes(ram.mem[addr : addr + len(want)])
    if got != want:
        bad = [i for i in range(len(want)) if got[i] != want[i]]
        old = sum(got[i] == 0xEE for i in bad)
        raise AssertionError(
            f"{where}: {len(bad)} of {len(want)} bytes are wrong, the first at 0x{addr + bad[0]:X}"
            + (". They still hold what was there before: never written" if old == len(bad) else "")
        )


@cocotb.test()
async def one_packet(dut):
    """512 bytes into a 512-byte buffer: the right bytes, nothing beside them, and Idle at the end."""
    b = await start(dut)
    data = packet(64)
    await b.arm(0x1000, 512)
    await b.stream.send(data)
    s = await b.status_after()
    assert s & IDLE, f"DMASR = 0x{s:08X}: not idle after the packet"
    check_memory(b.ram, 0x1000, data)
    assert b.ram.mem[0x0FF8:0x1000] == b"\xEE" * 8 and b.ram.mem[0x1200:0x1208] == b"\xEE" * 8, "wrote outside the buffer"
    assert await b.cpu.peek(LENGTH) == 512


@cocotb.test()
async def short_packet(dut):
    """The packet ends before the buffer does. LENGTH then says how much really arrived."""
    b = await start(dut)
    data = packet(21, seed=1)
    await b.arm(0x2000, 4096)
    await b.stream.send(data)
    assert await b.status_after() & IDLE
    assert await b.cpu.peek(LENGTH) == 21 * 8
    check_memory(b.ram, 0x2000, data)
    assert b.ram.mem[0x2000 + 168 : 0x2000 + 176] == b"\xEE" * 8


@cocotb.test()
async def never_crosses_4k(dut):
    """Start 24 bytes below a 4 KB boundary. The memory model objects to any burst that crosses it."""
    b = await start(dut)
    data = packet(100, seed=2)
    await b.arm(0x3000 - 24, 800)
    await b.stream.send(data)
    assert await b.status_after() & IDLE
    check_memory(b.ram, 0x3000 - 24, data)
    assert b.ram.bursts[0] == (0x3000 - 24, 3), f"the first burst is {b.ram.bursts[0]}, expected 3 beats up to the boundary"


@cocotb.test()
async def no_tlast_never_finishes(dut):
    """The whole buffer arrives but TLAST does not. No error, no Idle: the transfer just never ends."""
    b = await start(dut)
    await b.arm(0x1000, 256, IOC_EN)
    await b.stream.send(packet(32, seed=3), last=False)
    s = await b.status_after(clocks=5000)
    assert s & (IDLE | HALTED | INT_ERR) == 0, f"DMASR = 0x{s:08X}"
    assert int(dut.irq.value) == 0
    assert b.ram.beats == 32, "the data itself did get to memory"
    # The way out is a soft reset.
    await b.cpu.poke(DMACR, RESET)
    s = await b.status_after(until=HALTED)
    assert s & HALTED
    await b.arm(0x1000, 256)
    await b.stream.send(packet(32, seed=4))
    assert await b.status_after() & IDLE


@cocotb.test()
async def packet_too_long(dut):
    """More data than the buffer: an internal error and a halt, and not one byte past the end."""
    b = await start(dut)
    await b.arm(0x1000, 256, ERR_EN)
    send = cocotb.start_soon(b.stream.send(packet(40, seed=5)))
    s = await b.status_after()
    assert s & INT_ERR and s & HALTED and s & ERR_IRQ, f"DMASR = 0x{s:08X}"
    assert int(dut.irq.value) == 1
    assert b.ram.mem[0x1100:0x1108] == b"\xEE" * 8, "wrote past the end of the buffer"
    send.cancel()


@cocotb.test()
async def bad_address(dut):
    """The memory is 64 KB. A buffer beyond it comes back as a decode error."""
    b = await start(dut)
    await b.arm(0x2_0000, 64)
    await b.stream.send(packet(8))
    s = await b.status_after()
    assert s & DEC_ERR and s & HALTED, f"DMASR = 0x{s:08X}"


@cocotb.test()
async def refused_address(dut):
    """The memory answers SLVERR. That is a slave error and not a decode error."""
    b = await start(dut)
    b.ram.refuse = range(0x4000, 0x5000)
    await b.arm(0x4000, 64)
    await b.stream.send(packet(8))
    s = await b.status_after()
    assert s & SLV_ERR and s & HALTED and not s & DEC_ERR, f"DMASR = 0x{s:08X}"


@cocotb.test()
async def slow_responses(dut):
    """Eight bursts and a memory that answers very late. Idle may not come before the last answer."""
    b = await start(dut)
    b.ram.latency = 600
    data = packet(128, seed=8)
    await b.arm(0x1000, 1024)
    await b.stream.send(data)
    assert await b.status_after(clocks=20_000) & IDLE
    assert len(b.ram.bursts) == 8 and not b.ram._b, f"Idle, and {len(b.ram._b)} bursts have no response yet"
    check_memory(b.ram, 0x1000, data)


@cocotb.test()
async def interrupt(dut):
    """The interrupt is a level: it stays until software writes 1 to the status bit."""
    b = await start(dut)
    await b.arm(0x1000, 64, IOC_EN)
    await b.stream.send(packet(8))
    for _ in range(100):
        await RisingEdge(dut.aclk)
    assert int(dut.irq.value) == 1
    s = await b.cpu.peek(DMASR)
    assert s & IOC_IRQ
    await b.cpu.poke(DMASR, ERR_IRQ)
    assert await b.cpu.peek(DMASR) & IOC_IRQ, "writing 1 to another bit cleared IOC_Irq"
    await b.cpu.poke(DMASR, IOC_IRQ)
    await RisingEdge(dut.aclk)
    assert int(dut.irq.value) == 0


@cocotb.test()
async def full_speed(dut):
    """With a memory that is always ready, 32 KB move at close to one beat per clock."""
    b = await start(dut)
    await b.arm(0x0000, 32768)
    await b.stream.send(packet(4096, seed=6))
    assert await b.status_after() & IDLE
    clocks = b.ram.edges[-1] - b.ram.edges[0] + 1
    share = b.ram.beats / clocks
    dut._log.info(f"{b.ram.beats} beats in {clocks} clocks: {100 * share:.1f} % of the bus")
    assert share > 0.9, f"only {100 * share:.1f} % of the bus"


@cocotb.test()
async def random_transfers(dut):
    """40 packets of random length to random places, with gaps and stalls on every side."""
    b = await start(dut)
    rng = random.Random(7)
    b.stream.gap, b.ram.stall = 0.2, 0.3
    for n in range(40):
        beats, room = rng.randrange(1, 200), rng.randrange(0, 50)
        addr = rng.randrange(0, 0xE000) & ~7
        data = packet(beats, seed=n)
        b.ram.latency = rng.randrange(1, 30)
        await b.arm(addr, 8 * (beats + room))
        await b.stream.send(data)
        assert await b.status_after(clocks=20_000) & IDLE
        assert await b.cpu.peek(LENGTH) == 8 * beats
        check_memory(b.ram, addr, data, f"packet {n}, {beats} beats at 0x{addr:X}")


@pytest.mark.parametrize("hdl", f7lab.languages())
def test_s2mm_dma(hdl: str) -> None:
    f7lab.run(LAB, hdl, ["axil_bus", "s2mm_dma"], "s2mm_dma", "test_s2mm_dma")
