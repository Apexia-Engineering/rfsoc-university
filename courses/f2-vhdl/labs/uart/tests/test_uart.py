# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F2 module 17: uart_tx on its own, uart_rx against a Python serial line, and the echo."""
from __future__ import annotations

import random
from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, ReadOnly, RisingEdge, Timer

import f2lab

LAB = Path(__file__).resolve().parent.parent
CPB = 16  # clocks per bit in simulation: small, so tests run fast
PERIOD_NS = 10


async def start_clock(dut) -> None:
    cocotb.start_soon(Clock(dut.clk, PERIOD_NS, unit="ns").start())
    dut.rst.value = 1
    await ClockCycles(dut.clk, 3)
    await FallingEdge(dut.clk)
    dut.rst.value = 0


async def drive_line(line, byte: int, bit_ns: float, stop: int = 1) -> None:
    """Send one 8N1 frame on `line` from Python, with any bit time we like."""
    bits = [0] + [(byte >> i) & 1 for i in range(8)] + [stop]
    for b in bits:
        line.value = b
        await Timer(round(bit_ns * 1000), unit="ps")
    line.value = 1


async def read_line(dut, line, cpb: int) -> int:
    """Wait for a start bit on `line` and return the byte, sampling mid-bit."""
    while True:
        await RisingEdge(dut.clk)
        await ReadOnly()
        if int(line.value) == 0:
            break
    await ClockCycles(dut.clk, cpb // 2)
    await ReadOnly()
    assert int(line.value) == 0, "start bit did not last half a bit"
    byte = 0
    for i in range(8):
        await ClockCycles(dut.clk, cpb)
        await ReadOnly()
        byte |= int(line.value) << i
    await ClockCycles(dut.clk, cpb)
    await ReadOnly()
    assert int(line.value) == 1, f"stop bit is 0 after byte 0x{byte:02X}"
    return byte


# ---------------------------------------------------------------- uart_tx
@cocotb.test()
async def tx_sends_frames(dut):
    """Each byte leaves as start, LSB-first data, stop, at exactly CLKS_PER_BIT per bit."""
    dut.start.value = 0
    dut.data.value = 0
    await start_clock(dut)
    await ReadOnly()
    assert int(dut.tx.value) == 1, "tx should idle high"
    for byte in (0x55, 0x00, 0xFF, 0xA5, 0x01, 0x80):
        await FallingEdge(dut.clk)
        dut.data.value, dut.start.value = byte, 1
        reader = cocotb.start_soon(read_line(dut, dut.tx, CPB))
        await FallingEdge(dut.clk)
        dut.start.value = 0
        assert int(dut.busy.value) == 1, "busy should rise after start"
        got = await reader
        assert got == byte, f"sent 0x{byte:02X}, the line carried 0x{got:02X}"
        while int(dut.busy.value):
            await FallingEdge(dut.clk)


# ---------------------------------------------------------------- uart_rx
async def rx_collect(dut, out: list) -> None:
    while True:
        await RisingEdge(dut.clk)
        await ReadOnly()
        if int(dut.valid.value):
            out.append(("byte", int(dut.data.value)))
        if int(dut.frame_err.value):
            out.append(("frame_err", None))


@cocotb.test()
async def rx_receives_bytes(dut):
    """Every byte value at the exact baud rate, back to back."""
    dut.rx.value = 1
    await start_clock(dut)
    got: list = []
    cocotb.start_soon(rx_collect(dut, got))
    for byte in range(256):
        await drive_line(dut.rx, byte, CPB * PERIOD_NS)
    await ClockCycles(dut.clk, 2 * CPB)
    assert got == [("byte", b) for b in range(256)], f"first difference at {next(i for i, (g, b) in enumerate(zip(got + [None] * 256, range(256))) if g != ('byte', b))}"


@cocotb.test()
async def rx_tolerates_clock_error(dut):
    """The far end's clock is 2 % fast or slow: bytes still arrive intact."""
    dut.rx.value = 1
    await start_clock(dut)
    got: list = []
    cocotb.start_soon(rx_collect(dut, got))
    rng = random.Random(17)
    sent = []
    for err in (1.02, 0.98):
        for _ in range(40):
            byte = rng.randrange(256)
            sent.append(byte)
            await drive_line(dut.rx, byte, CPB * PERIOD_NS * err)
    await ClockCycles(dut.clk, 2 * CPB)
    assert got == [("byte", b) for b in sent], "bytes were lost or corrupted with a 2 % baud error"


@cocotb.test()
async def rx_rejects_glitches_and_bad_frames(dut):
    """A short low pulse is not a start bit; a low stop bit is a framing error, not a byte."""
    dut.rx.value = 1
    await start_clock(dut)
    got: list = []
    cocotb.start_soon(rx_collect(dut, got))
    dut.rx.value = 0  # a glitch, a quarter of a bit long
    await Timer(CPB * PERIOD_NS // 4, unit="ns")
    dut.rx.value = 1
    await ClockCycles(dut.clk, 3 * CPB)
    assert got == [], f"a glitch was taken for a start bit: {got}"
    await drive_line(dut.rx, 0x3C, CPB * PERIOD_NS, stop=0)
    await ClockCycles(dut.clk, 3 * CPB)  # the line is high again: let the receiver resync
    await drive_line(dut.rx, 0xC3, CPB * PERIOD_NS)
    await ClockCycles(dut.clk, 2 * CPB)
    assert got == [("frame_err", None), ("byte", 0xC3)], f"got {got}"


# ---------------------------------------------------------------- uart_echo
@cocotb.test()
async def echo_returns_every_byte(dut):
    """Bytes sent 1 % fast and back to back all come back, in order."""
    dut.rx.value = 1
    await start_clock(dut)
    rng = random.Random(170)
    sent = [rng.randrange(256) for _ in range(40)]
    echoed: list = []

    async def listen():
        while True:
            echoed.append(await read_line(dut, dut.tx, CPB))

    cocotb.start_soon(listen())
    for byte in sent:
        await drive_line(dut.rx, byte, CPB * PERIOD_NS * 0.99)
    await ClockCycles(dut.clk, 40 * CPB)  # the FIFO drains a few bytes behind the sender
    assert echoed == sent, f"sent {len(sent)} bytes, {len(echoed)} came back; first {echoed[:8]}"


RX = "uart_rx.vhd"
CASES = [
    ("uart_tx", ["uart_tx.vhd"], "tx_sends_frames"),
    ("uart_rx", [RX], "rx_receives_bytes"),
    ("uart_rx", [RX], "rx_tolerates_clock_error"),
    ("uart_rx", [RX], "rx_rejects_glitches_and_bad_frames"),
    ("uart_echo", ["uart_tx.vhd", RX, "../vunit/rtl/fifo_sync.vhd", "uart_echo.vhd"], "echo_returns_every_byte"),
]


@pytest.mark.parametrize(("top", "sources", "test"), CASES, ids=[c[2] for c in CASES])
def test_uart(top: str, sources: list[str], test: str) -> None:
    f2lab.run(LAB, sources, top, "test_uart", parameters={"CLKS_PER_BIT": CPB}, tag=test, testcase=test)
