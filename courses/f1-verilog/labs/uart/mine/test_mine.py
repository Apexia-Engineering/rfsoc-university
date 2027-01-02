# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Your tests for the capstone. `make mutate` shows which planted bugs the given tests miss.
Write a test for each of them here. A test belongs to the design its name starts with: rx_ for
uart_rx, fifo_ for fifo_sync, top_ for uart_fifo. See tests/test_uart.py for the helpers."""
from __future__ import annotations

import cocotb

from f1lab import tick, uint
from uartlab import reset


@cocotb.test()
async def fifo_starts_empty(dut):
    """An example to copy. It passes, and it catches nothing that the given tests miss."""
    await reset(dut, wr=0, rd=0, din=0)
    await tick(dut)
    assert uint(dut.empty) == 1 and uint(dut.full) == 0 and uint(dut.count) == 0
