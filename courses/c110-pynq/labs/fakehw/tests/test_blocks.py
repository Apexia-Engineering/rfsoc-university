# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Each fake block against the sentences of its product guide."""
import asyncio

import numpy as np
import pytest

import fakehw as fh
from fakehw import dma as d
from fakehw import gpio as g
from fakehw import intc as i

BASE = 0xA000_0000


@pytest.fixture
def m():
    return fh.Machine(budget=2000)


def dma_at(m, **kw):
    block = m.bus.attach(BASE, 0x1000, fh.AxiDma(m.dram, **kw))
    return block, fh.MMIO(BASE, 0x1000, m.bus)


def start(mmio, side, buf, nbytes=None, cr=d.RS):
    mmio.write(side + d.DMACR, cr)
    mmio.write(side + d.ADDR, buf.physical_address & 0xFFFFFFFF)
    mmio.write(side + d.ADDR_MSB, buf.physical_address >> 32)
    mmio.write(side + d.LENGTH, nbytes or buf.nbytes)


def until_idle(mmio, side):
    while not mmio.read(side + d.DMASR) & (d.IDLE | d.HALTED):
        pass
    return mmio.read(side + d.DMASR)


# ------------------------------------------------------------------ bus and MMIO
def test_mmio_checks_arguments_as_pynq_does(m):
    m.bus.attach(BASE, 0x10, fh.RegBlock({0: 0x89ABCDEF, 4: 0x01234567}))
    r = fh.MMIO(BASE, 0x10, m.bus)
    assert r.read(0) == 0x89ABCDEF and r.read(0, 1) == 0xEF and r.read(0, 2) == 0xCDEF
    assert r.read(0, 8) == 0x0123456789ABCDEF and r.read(0, 8, "big") == 0x89ABCDEF01234567
    with pytest.raises(MemoryError, match="multiple of 4"):
        r.read(2)
    with pytest.raises(ValueError, match="int or bytes"):
        r.write(0, np.int64(1))
    with pytest.raises(IndexError):
        r.read(0x10)
    r.write(0, (7).to_bytes(4, "little") + (9).to_bytes(4, "little"))
    assert list(r.array[0:2]) == [7, 9]


def test_nothing_there_is_an_error_and_endless_polling_ends(m):
    with pytest.raises(fh.BusError):
        fh.MMIO(0xB000_0000, 4, m.bus).read()
    m.bus.attach(BASE, 4, fh.RegBlock({}))
    r = fh.MMIO(BASE, 4, m.bus)
    with pytest.raises(fh.SimTimeout):
        while not r.read():
            pass


# ------------------------------------------------------------------ AXI DMA (PG021)
def test_dma_reset_state_and_run_bit(m):
    _, r = dma_at(m)
    assert r.read(d.S2MM + d.DMACR) == 0x10002
    assert r.read(d.S2MM + d.DMASR) & 0xFFFF == d.HALTED
    r.write(d.S2MM + d.DMACR, d.RS)
    assert r.read(d.S2MM + d.DMASR) & 3 == 0  # running, and Idle is 0 before the first transfer


@pytest.mark.parametrize("sent,expect", [(256, 256), (64, 64)])
def test_dma_ends_at_tlast_and_reports_the_bytes_written(m, sent, expect):
    block, r = dma_at(m)
    buf = fh.allocate(64, "u4")
    block.feed(np.arange(sent // 4, dtype="u4") + 1)
    start(r, d.S2MM, buf)
    assert until_idle(r, d.S2MM) & d.IOC_IRQ
    assert r.read(d.S2MM + d.LENGTH) == expect
    assert list(buf[: expect // 4]) == list(range(1, expect // 4 + 1)) and not buf[expect // 4 :].any()


def test_dma_without_tlast_never_finishes(m):
    block, r = dma_at(m)
    block.feed(bytes(256), last=False)
    start(r, d.S2MM, fh.allocate(64, "u4"))
    with pytest.raises(fh.SimTimeout):
        until_idle(r, d.S2MM)


def test_dma_longer_packet_is_an_internal_error_and_needs_a_reset(m):
    block, r = dma_at(m)
    block.feed(bytes(512))
    start(r, d.S2MM, fh.allocate(64, "u4"))
    sr = until_idle(r, d.S2MM)
    assert sr & d.INT_ERR and sr & d.HALTED and sr & d.ERR_IRQ and not sr & d.IDLE
    assert not r.read(d.S2MM + d.DMACR) & d.RS
    r.write(d.MM2S + d.DMACR, d.RESET)  # either channel's reset bit resets both
    assert r.read(d.S2MM + d.DMASR) & 0xFFFF == d.HALTED


def test_dma_bad_address_is_a_decode_error(m):
    block, r = dma_at(m)
    block.feed(bytes(16))
    r.write(d.S2MM + d.DMACR, d.RS)
    r.write(d.S2MM + d.ADDR, 0x40)
    r.write(d.S2MM + d.LENGTH, 16)
    assert until_idle(r, d.S2MM) & d.DEC_ERR


def test_dma_loopback_and_interrupt_line(m):
    block, r = dma_at(m, loopback=True)
    a, b = fh.allocate(32, "u4"), fh.allocate(32, "u4")
    a[:] = np.arange(32)
    start(r, d.S2MM, b, cr=d.RS | d.IOC_EN)
    start(r, d.MM2S, a)
    until_idle(r, d.S2MM)
    assert (b == a).all() and block.s2mm.irq and not block.mm2s.irq
    r.write(d.S2MM + d.DMASR, d.IOC_IRQ)
    assert not block.s2mm.irq


def test_cached_buffers_go_stale_until_told(m):
    block, r = dma_at(m)
    buf = fh.allocate(64, "u4", cacheable=1)
    buf[:] = 7
    block.feed(np.full(64, 9, "u4"))
    start(r, d.S2MM, buf)
    until_idle(r, d.S2MM)
    assert (buf == 7).all()  # the DMA is done; the processor still sees its old copy
    buf.evict([1])
    assert list(buf[15:33:16]) == [7, 9]  # one 64-byte line is fresh, its neighbours are not
    buf.invalidate()
    assert (buf == 9).all()
    part = buf[16:]
    assert part.physical_address == buf.physical_address + 64


# ------------------------------------------------------------------ AXI GPIO (PG144) and AXI INTC
def test_gpio_outputs_read_zero_and_isr_toggles_on_write(m):
    block = m.bus.attach(BASE, 0x1000, fh.AxiGpio(width=4))
    r = fh.MMIO(BASE, 0x1000, m.bus)
    r.write(g.TRI, 0)
    r.write(g.DATA, 0xA)
    assert block.pads == 0xA and r.read(g.DATA) == 0
    r.write(g.TRI, 0xF)
    block.drive(0x3)
    assert r.read(g.DATA) == 3 and r.read(g.ISR) == 1 and not block.irq
    r.write(g.GIER, 0x80000000)
    r.write(g.IER, 1)
    assert block.irq
    r.write(g.ISR, 1)
    assert r.read(g.ISR) == 0
    r.write(g.ISR, 1)
    assert r.read(g.ISR) == 1  # toggle-on-write: writing 1 to a clear bit sets it


def test_intc_level_repeats_and_edge_does_not(m):
    line = [False]
    for edge in (0, 1):
        m = fh.Machine(budget=2000)
        line[0] = False
        m.bus.attach(BASE, 0x1000, fh.AxiIntc([lambda: line[0]], edge=edge))
        r = fh.MMIO(BASE, 0x1000, m.bus)
        assert r.read(i.IVR) == 0xFFFFFFFF
        r.write(i.SIE, 1)
        r.write(i.MER, 3)
        line[0] = True  # and nobody clears the source
        assert r.read(i.IPR) == 1 and r.read(i.IVR) == 0
        r.write(i.IAR, 1)
        assert r.read(i.ISR) == (0 if edge else 1)


@pytest.mark.parametrize("edge", [0, 1])
def test_interrupt_wait_and_the_extra_wakeup(edge):
    m = fh.Machine(budget=20_000)
    gpio = m.bus.attach(BASE, 0x1000, fh.AxiGpio())
    intc = m.bus.attach(BASE + 0x10000, 0x1000, fh.AxiIntc([lambda: gpio.irq], edge=edge))
    r = fh.MMIO(BASE, 0x1000, m.bus)
    r.write(g.GIER, 0x80000000)
    r.write(g.IER, 1)
    pin = fh.Interrupt(intc, BASE + 0x10000, 0, patience=200)
    m.bus.after(5000, lambda: gpio.drive(1))
    asyncio.run(pin.wait())
    assert m.bus.now >= 5000 and pin.count == 1
    r.write(g.ISR, 1)  # the driver clears the source
    if not edge:
        # wait() acknowledged the controller while the source was still high, so a level input
        # was captured a second time: the next wait returns at once, with nothing new to see
        asyncio.run(pin.wait())
    with pytest.raises(fh.SimTimeout):
        asyncio.run(pin.wait())


def test_packet_generator_follows_its_vhdl(m):
    sent = []
    m.bus.attach(BASE, 0x10000, fh.PacketGenerator(sent.append))
    r = fh.MMIO(BASE, 0x10000, m.bus)
    r.write(0x8, 0x1234)
    assert r.read(0x8) == 0x1234  # a spare register: it reads back and does nothing
    r.write(0x0, 64)
    r.write(0x4, 1)
    r.write(0x4, 1)
    assert sent == [64]  # a rising edge, not a level
    assert r.read(0x10) == 64 and r.read(0xFF0) == 64  # only four address bits are decoded


# ------------------------------------------------------------------ binding
def test_binding_rules(m):
    class Pg(fh.DefaultIP):
        bindto = ["xilinx.com:ip:fake_pg:1.0"]

    class Cap(fh.DefaultHierarchy):
        @staticmethod
        def checkhierarchy(description):
            return "pg" in description["ip"]

    m.bus.attach(BASE, 0x1000, fh.RegBlock({0: 5}))
    ips = {"cap/pg": {"type": "xilinx.com:ip:fake_pg:1.0", "phys_addr": BASE, "addr_range": 0x1000}}
    ol = fh.FakeOverlay(ips, m.bus)
    assert type(ol.cap) is Cap and type(ol.cap.pg) is Pg and ol.cap.pg.read(0) == 5 and ol.cap.pg is ol.cap.pg
    ips["cap/pg"]["type"] = "xilinx.com:ip:fake_pg:1.1"
    with pytest.warns(UserWarning, match="Use ignore_version=True"):
        ol = fh.FakeOverlay(ips, m.bus)
    assert type(ol.cap.pg) is fh.DefaultIP
    assert type(fh.FakeOverlay(ips, m.bus, ignore_version=True).cap.pg) is Pg
    with pytest.raises(AttributeError, match="Could not find IP or hierarchy nope in overlay"):
        ol.nope
