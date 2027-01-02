# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F1 module 12: the tests that come with the capstone. They are good, and they have holes.
mine/test_mine.py is where you close them. A test belongs to the design its name starts with:
tx_ for uart_tx, rx_ for uart_rx, fifo_ for fifo_sync, top_ for uart_fifo."""
from __future__ import annotations

import random
from pathlib import Path

import cocotb
import pytest
from cocotb.triggers import ClockCycles, Timer

import uartlab
from f1lab import drive, tick, uint
from uartlab import CPB, DEPTH, PERIOD_NS, read_frame, reset, send_frame

BIT = CPB * PERIOD_NS  # ns


# ---------------------------------------------------------------- uart_tx
@cocotb.test()
async def tx_frames_are_exact(dut):
    """Every clock of the line, for bytes sent with no gap between them."""
    await reset(dut, in_valid=0, in_data=0)
    assert uint(dut.tx) == 1, "the line must idle high"
    data = [0x55, 0x00, 0xFF, 0xA5, 0x01, 0x80]
    want = [b for byte in data for bit in [0, *[(byte >> i) & 1 for i in range(8)], 1] for b in [bit] * CPB]
    todo = list(data)
    for n, bit in enumerate(want):
        drive(dut, in_valid=int(bool(todo)), in_data=todo[0] if todo else 0xEE)
        await Timer(1, unit="ns")
        taken = bool(todo) and uint(dut.in_ready)
        assert uint(dut.in_ready) == (n % (10 * CPB) == 0), f"clock {n}: in_ready is {uint(dut.in_ready)}"
        await tick(dut)
        if taken:
            todo.pop(0)
        assert uint(dut.tx) == bit, f"byte {n // (10 * CPB)}, bit {n // CPB % 10}, clock {n % CPB} of it: tx is {uint(dut.tx)}, expected {bit}"
    await tick(dut, in_valid=0)
    assert uint(dut.tx) == 1, "the line must idle high after the last frame"


# ---------------------------------------------------------------- uart_rx
async def listen(dut, got: list) -> None:
    while True:
        await tick(dut)
        if uint(dut.valid):
            got.append(uint(dut.data))
        if uint(dut.frame_err):
            got.append("frame_err")


async def receive(dut, data: list[int], bit_ns: float = BIT, gap_ns: float = 0) -> None:
    """Send `data` down the line and expect exactly those bytes."""
    got: list = []
    watcher = cocotb.start_soon(listen(dut, got))
    for byte in data:
        await send_frame(dut.rx, byte, bit_ns)
        if gap_ns:
            await Timer(round(gap_ns), unit="ns")
    await ClockCycles(dut.clk, 2 * CPB)
    watcher.cancel()
    bad = next((i for i, (g, d) in enumerate(zip([*got, *[None] * len(data)], data)) if g != d), None)
    assert got == data, f"sent {len(data)} bytes, got {len(got)}; byte {bad} was 0x{data[bad or 0]:02X}, received {got[bad] if bad is not None and bad < len(got) else 'nothing'}"


@cocotb.test()
async def rx_every_byte(dut):
    """All 256 values at the exact rate, one after the other."""
    await reset(dut, rx=1)
    await receive(dut, list(range(256)))


@cocotb.test()
async def rx_far_end_is_fast(dut):
    """Bits 4 % shorter than ours, no gaps. The limit at 16 clocks per bit is 4.4 %."""
    await reset(dut, rx=1)
    rng = random.Random(1)
    await Timer(3, unit="ns")  # the far end's edges have no relation to our clock
    await receive(dut, [rng.randrange(256) for _ in range(80)], bit_ns=0.96 * BIT)


@cocotb.test()
async def rx_far_end_is_slow(dut):
    """Bits 5 % longer than ours. The limit is 5.6 %."""
    await reset(dut, rx=1)
    rng = random.Random(2)
    await Timer(7, unit="ns")
    await receive(dut, [rng.randrange(256) for _ in range(80)], bit_ns=1.05 * BIT)


@cocotb.test()
async def rx_ignores_a_glitch(dut):
    await reset(dut, rx=1)
    got: list = []
    cocotb.start_soon(listen(dut, got))
    dut.rx.value = 0
    await Timer(BIT // 4, unit="ns")
    dut.rx.value = 1
    await ClockCycles(dut.clk, 12 * CPB)
    assert got == [], f"a quarter-bit glitch was taken for a frame: {got}"


@cocotb.test()
async def rx_flags_a_missing_stop_bit(dut):
    await reset(dut, rx=1)
    got: list = []
    cocotb.start_soon(listen(dut, got))
    await send_frame(dut.rx, 0x3C, stop=0)
    await ClockCycles(dut.clk, 2 * CPB)
    await send_frame(dut.rx, 0xC3)
    await ClockCycles(dut.clk, 2 * CPB)
    assert got == ["frame_err", 0xC3], f"expected a frame_err and then 0xC3, got {got}"


# ---------------------------------------------------------------- fifo_sync
@cocotb.test()
async def fifo_matches_a_list(dut):
    """Random writes and reads against a Python list, with the flags checked every clock."""
    await reset(dut, wr=0, rd=0, din=0)
    rng = random.Random(3)
    model: list[int] = []
    most = 0
    for n in range(3000):
        lean = 0.75 if (n // 60) % 2 else 0.25  # fill for a while, then drain for a while
        wr = int(rng.random() < lean and len(model) < DEPTH)
        rd = int(rng.random() < 1 - lean and len(model) > 0)
        din = rng.randrange(256)
        if model:
            assert uint(dut.dout) == model[0], f"clock {n}: dout is {uint(dut.dout)}, the oldest word is {model[0]}"
        await tick(dut, wr=wr, rd=rd, din=din)
        if rd:
            model.pop(0)
        if wr:
            model.append(din)
        most = max(most, len(model))
        flags = (uint(dut.count), uint(dut.empty), uint(dut.full))
        want = (len(model), int(not model), int(len(model) == DEPTH))
        assert flags == want, f"clock {n}: (count, empty, full) is {flags}, expected {want}"
    assert most == DEPTH, "the test never filled the FIFO"


# ---------------------------------------------------------------- uart_fifo
@cocotb.test()
async def top_sends_and_receives(dut):
    """Both directions at once, with the far end written in Python and a slow reader."""
    await reset(dut, rx=1, in_valid=0, in_data=0, out_ready=0)
    rng = random.Random(4)
    down = [rng.randrange(256) for _ in range(30)]  # from the host to the line
    up = [rng.randrange(256) for _ in range(30)]  # from the line to the host
    heard: list[int] = []
    taken: list[int] = []

    async def far_end_listens():
        while True:
            heard.append(await read_frame(dut.tx))

    async def far_end_talks():
        for byte in up:
            await send_frame(dut.rx, byte)

    cocotb.start_soon(far_end_listens())
    cocotb.start_soon(far_end_talks())
    todo = list(down)
    for _ in range(40 * 10 * CPB):
        drive(dut, in_valid=int(bool(todo)), in_data=todo[0] if todo else 0, out_ready=int(rng.random() < 0.02))
        await Timer(1, unit="ns")
        accepted = bool(todo) and uint(dut.in_ready)
        if uint(dut.out_valid) and uint(dut.out_ready):
            taken.append(uint(dut.out_data))
        await tick(dut)
        if accepted:
            todo.pop(0)
        assert uint(dut.rx_lost) == 0 and uint(dut.frame_err) == 0
    assert heard == down, f"the far end heard {len(heard)} of {len(down)} bytes correctly: {heard[:6]}"
    assert taken == up, f"the host got {len(taken)} of {len(up)} bytes: {taken[:6]}"


# ---------------------------------------------------------------- pytest
@pytest.mark.parametrize("top", list(uartlab.DESIGNS))
def test_design(top: str) -> None:
    failed = uartlab.build_and_run(top, Path(__file__), tag=top)
    assert not failed, f"{top}: failed {', '.join(failed)}"


@pytest.mark.parametrize("top", ["uart_rx", "fifo_sync", "uart_fifo"])
def test_with_mine(top: str) -> None:
    """Your own tests, from mine/test_mine.py."""
    import os

    folder = "solution" if os.environ.get("F1_SRC", "rtl") == "solution" else "mine"
    mine = uartlab.LAB / folder / "test_mine.py"
    if not uartlab.tests_for(top, mine):
        pytest.skip(f"no test for {top} in {folder}/test_mine.py")
    failed = uartlab.build_and_run(top, mine, tag=f"{top}-mine")
    assert not failed, f"{top}: failed {', '.join(failed)}"
