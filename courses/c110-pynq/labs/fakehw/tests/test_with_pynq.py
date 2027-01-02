# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""PYNQ's own drivers on the fake blocks. Skipped where pynq is not installed, as in CI.

On a laptop: python3.12 -m venv v && . v/bin/activate && pip install pynq pytest
Nothing here touches a board: the device below is a dictionary of fake blocks.
"""
import asyncio

import numpy as np
import pytest

import fakehw as fh
from fakehw import dma as d
from fakehw import gpio as g

pynq = pytest.importorskip("pynq")
from pynq import interrupt as pynq_interrupt  # noqa: E402
from pynq.lib import AxiGPIO  # noqa: E402
from pynq.lib.dma import DMA  # noqa: E402

DMA_BASE, GPIO_BASE, INTC_BASE = 0xA000_0000, 0xA001_0000, 0xA002_0000
DMA_PARAMS = {
    "c_include_sg": "0", "c_include_mm2s": "1", "c_include_s2mm": "1", "c_sg_length_width": "14",
    "c_m_axi_mm2s_data_width": "128", "c_m_axi_s2mm_data_width": "128",
}


class FakeDevice:
    """Just enough of pynq.Device for MMIO, DefaultIP and Interrupt."""

    timestamp = "fake"

    def __init__(self, bus):
        self.bus = bus
        self.ip_dict = {"intc": {"phys_addr": INTC_BASE}}
        self.interrupt_pins = self.interrupt_controllers = {}

    def has_capability(self, cap):
        return cap == "MEMORY_MAPPED"

    def mmap(self, base, length):
        return fh.bus.RegisterWindow(self.bus, base, length // 4)


class FakeUio:
    """What PYNQ's UioController is to the GIC: call the controller back when its output is high."""

    def __init__(self, m, intc):
        self.m, self.intc, self.turns = m, intc, 0

    def add_event(self, event, number):
        asyncio.get_running_loop().call_soon(self._watch, event)  # never inside add_event, like the real one

    def _watch(self, event):
        self.turns += 1
        self.m.bus.tick(100)
        if self.intc.irq:
            event.set()
        elif self.turns < 5000:
            asyncio.get_running_loop().call_soon(self._watch, event)


@pytest.fixture
def board(monkeypatch):
    m = fh.Machine(budget=5000)
    m.dma = m.bus.attach(DMA_BASE, 0x1000, fh.AxiDma(m.dram, length_width=14))
    m.gpio = m.bus.attach(GPIO_BASE, 0x1000, fh.AxiGpio(width=4))
    m.intc = m.bus.attach(INTC_BASE, 0x1000, fh.AxiIntc([lambda: m.dma.s2mm.irq, lambda: m.gpio.irq]))
    dev = FakeDevice(m.bus)
    dev.interrupt_controllers = {"intc": {"parent": "", "index": 0, "raw_irq": 121}}
    dev.interrupt_pins = {
        "axi_dma/s2mm_introut": {"controller": "intc", "index": 0, "fullpath": "axi_dma/s2mm_introut"},
        "btns/ip2intc_irpt": {"controller": "intc", "index": 1, "fullpath": "btns/ip2intc_irpt"},
    }
    monkeypatch.setattr(pynq.Device, "_active_device", dev, raising=False)
    uio = {121: FakeUio(m, m.intc)}
    dev._interrupt_state = {"timestamp": dev.timestamp, "controllers": {}, "uio": uio}
    if hasattr(pynq_interrupt._InterruptController, "_controllers"):  # before 4.1 the class kept this state
        monkeypatch.setattr(pynq_interrupt._InterruptController, "_controllers", [])
        monkeypatch.setattr(pynq_interrupt._InterruptController, "_uio_devices", uio)
    m.dev = dev
    return m


def dma_driver(m, interrupts=False):
    pins = {"s2mm_introut": m.dev.interrupt_pins["axi_dma/s2mm_introut"]} if interrupts else {}
    return DMA({"device": m.dev, "phys_addr": DMA_BASE, "addr_range": 0x1000, "parameters": DMA_PARAMS,
                "interrupts": pins, "fullpath": "axi_dma"})


def test_real_dma_driver_receives(board):
    drv, buf = dma_driver(board), board.dram.allocate(64, "i2")
    board.dma.feed(np.arange(64, dtype="i2"))
    drv.recvchannel.transfer(buf)
    drv.recvchannel.wait()
    assert drv.recvchannel.transferred == 128 and (buf == np.arange(64)).all()


def test_real_dma_driver_short_packet_and_limits(board):
    drv, buf = dma_driver(board), board.dram.allocate(64, "i2")
    board.dma.feed(np.ones(8, dtype="i2"))
    drv.recvchannel.transfer(buf)
    drv.recvchannel.wait()
    assert drv.recvchannel.transferred == 16  # no exception: the caller has to look
    big = board.dram.allocate(1 << 14, "u1")
    with pytest.raises(ValueError, match="16384 bytes, which exceeds the maximum DMA buffer size 16383"):
        drv.recvchannel.transfer(big)


def test_real_dma_driver_hangs_without_tlast_and_then_refuses(board):
    drv, buf = dma_driver(board), board.dram.allocate(64, "i2")
    board.dma.feed(np.ones(64, dtype="i2"), last=False)
    drv.recvchannel.transfer(buf)
    with pytest.raises(fh.SimTimeout):
        drv.recvchannel.wait()
    board.bus.budget *= 2
    with pytest.raises(RuntimeError, match="DMA channel not idle"):
        drv.recvchannel.transfer(buf)


def test_real_dma_driver_names_the_error_only_if_it_is_already_waiting(board):
    drv, buf = dma_driver(board), board.dram.allocate(64, "i2")
    board.bus.after(3000, lambda: board.dma.feed(np.ones(128, dtype="i2")))
    drv.recvchannel.transfer(buf)
    with pytest.raises(RuntimeError, match="DMA Internal Error"):
        drv.recvchannel.wait()


def test_real_dma_driver_error_then_reset(board):
    drv, buf = dma_driver(board), board.dram.allocate(64, "i2")
    board.dma.feed(np.ones(128, dtype="i2"))  # the error comes before wait() is called
    drv.recvchannel.transfer(buf)
    with pytest.raises(RuntimeError, match="DMA channel not started"):
        drv.recvchannel.wait()
    assert drv.recvchannel.error
    with pytest.raises(RuntimeError, match="DMA channel not started"):
        drv.recvchannel.transfer(buf)
    drv.write(0x30, 0x4)
    drv.sendchannel.start()
    drv.recvchannel.start()
    board.dma.feed(np.full(64, 3, dtype="i2"))
    drv.recvchannel.transfer(buf)
    drv.recvchannel.wait()
    assert (buf == 3).all()


def test_real_interrupt_wait_async(board):
    async def go():
        drv, buf = dma_driver(board, interrupts=True), board.dram.allocate(64, "i2")
        for k in (1, 2, 3):
            board.bus.after(3000, lambda k=k: board.dma.feed(np.full(64, k, dtype="i2")))
            drv.recvchannel.transfer(buf)
            await asyncio.wait_for(drv.recvchannel.wait_async(), 5)
            assert (buf == k).all()

    asyncio.run(go())


def test_real_wait_async_never_sees_an_error(board):
    async def go():
        drv, buf = dma_driver(board, interrupts=True), board.dram.allocate(64, "i2")
        board.bus.after(3000, lambda: board.dma.feed(np.ones(128, dtype="i2")))  # twice what we asked for
        drv.recvchannel.transfer(buf)
        with pytest.raises(asyncio.TimeoutError):
            await asyncio.wait_for(drv.recvchannel.wait_async(), 0.5)
        assert drv.recvchannel.error

    asyncio.run(go())


def gpio_driver(m, interrupts):
    pins = {"ip2intc_irpt": m.dev.interrupt_pins["btns/ip2intc_irpt"]} if interrupts else {}
    return AxiGPIO({"device": m.dev, "phys_addr": GPIO_BASE, "addr_range": 0x1000, "interrupts": pins})


def test_real_gpio_output_reads_come_from_python(board):
    ch = gpio_driver(board, False).channel1
    ch.setdirection("out")
    ch.setlength(4)
    ch[0:4].write(5)
    reads = board.bus.reads
    assert ch[0:4].read() == 5 and board.bus.reads == reads  # no bus access at all
    assert board.gpio.pads == 0  # TRI still makes every pin an input, so nothing drives the LEDs
    board.bus.write32(GPIO_BASE + g.TRI, 0)
    assert board.gpio.pads == 5
    with pytest.raises(RuntimeError, match="You cannot read from an output"):
        ch.read()


def test_real_gpio_inout_read_turns_an_output_off(board):
    ch = gpio_driver(board, False).channel1  # the default direction is inout
    ch[0:4].write(5)
    assert board.gpio.pads == 5
    ch[0:4].read()
    assert board.gpio.pads == 0


def test_real_gpio_wait_for_value(board):
    async def go():
        ch = gpio_driver(board, True).channel1
        ch.setdirection("in")
        board.bus.after(2000, lambda: board.gpio.drive(1))
        await asyncio.wait_for(ch[0].wait_for_value_async(1), 5)
        board.bus.after(2000, lambda: board.gpio.drive(0))
        await asyncio.wait_for(ch[0].wait_for_value_async(0), 5)

    asyncio.run(go())


def test_dma_error_bits_are_the_ones_pynq_checks():
    assert d.INT_ERR | d.SLV_ERR | d.DEC_ERR == 0x70
