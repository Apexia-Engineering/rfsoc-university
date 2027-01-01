# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Tests that close the holes in tests/test_uart.py (reference answer)."""
from __future__ import annotations

import cocotb
from cocotb.triggers import ClockCycles, Timer

from f1lab import tick, uint
from uartlab import CPB, DEPTH, PERIOD_NS, reset, send_frame


@cocotb.test()
async def rx_reports_a_break_once(dut):
    """A line held low for 30 bits, as when the far end has no power, is one error and not three."""
    await reset(dut, rx=1)
    errors = good = 0

    async def watch():
        nonlocal errors, good
        while True:
            await tick(dut)
            errors += uint(dut.frame_err)
            good += uint(dut.valid)

    cocotb.start_soon(watch())
    dut.rx.value = 0
    await Timer(30 * CPB * PERIOD_NS, unit="ns")
    dut.rx.value = 1
    await ClockCycles(dut.clk, 2 * CPB)
    assert (errors, good) == (1, 0), f"a break gave {errors} frame errors and {good} bytes, expected 1 and 0"
    await send_frame(dut.rx, 0x42)
    await ClockCycles(dut.clk, 2 * CPB)
    assert good == 1 and uint(dut.data) == 0x42, "the receiver did not recover after the break"


@cocotb.test()
async def fifo_refuses_when_full(dut):
    """Writes into a full FIFO are dropped, and the words inside stay as they were."""
    await reset(dut, wr=0, rd=0, din=0)
    for i in range(DEPTH + 3):
        await tick(dut, wr=1, din=10 + i)
    assert uint(dut.count) == DEPTH and uint(dut.full) == 1, f"count is {uint(dut.count)} after {DEPTH + 3} writes"
    for i in range(DEPTH):
        assert uint(dut.dout) == 10 + i, f"word {i} is {uint(dut.dout)}, expected {10 + i}"
        await tick(dut, wr=0, rd=1)
    assert uint(dut.empty) == 1


@cocotb.test()
async def fifo_refuses_when_empty(dut):
    """Reads from an empty FIFO do nothing, also in the clock of the first write."""
    await reset(dut, wr=0, rd=0, din=0)
    for _ in range(3):
        await tick(dut, rd=1)
        assert uint(dut.count) == 0 and uint(dut.empty) == 1, f"count is {uint(dut.count)} after reading an empty FIFO"
    await tick(dut, rd=1, wr=1, din=77)
    await tick(dut, rd=0, wr=0)
    assert uint(dut.count) == 1 and uint(dut.dout) == 77


@cocotb.test()
async def top_counts_lost_bytes(dut):
    """Nobody reads: the FIFO keeps the first DEPTH bytes, and rx_lost pulses for each later one."""
    await reset(dut, rx=1, in_valid=0, in_data=0, out_ready=0)
    lost = 0

    async def watch():
        nonlocal lost
        while True:
            await tick(dut)
            lost += uint(dut.rx_lost)

    watcher = cocotb.start_soon(watch())
    for i in range(DEPTH + 2):
        await send_frame(dut.rx, 0x30 + i)
    await ClockCycles(dut.clk, 2 * CPB)
    watcher.cancel()
    assert lost == 2, f"rx_lost was high for {lost} clocks, expected 2"
    await tick(dut)
    for i in range(DEPTH):
        assert uint(dut.out_valid) == 1 and uint(dut.out_data) == 0x30 + i, f"byte {i} is 0x{uint(dut.out_data):02X}"
        await tick(dut, out_ready=1)
    assert uint(dut.out_valid) == 0
