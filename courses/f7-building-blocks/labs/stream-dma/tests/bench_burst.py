# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Not a test: measures how much of the memory bus the DMA uses. sweep.py runs it."""
from __future__ import annotations

import json
import os

import cocotb
from cocotb.clock import Clock

from axi_bfm import reset
from test_s2mm_dma import IDLE, Bench, packet


@cocotb.test()
async def measure(dut):
    cocotb.start_soon(Clock(dut.aclk, 10, unit="ns").start())
    b = Bench(dut)
    b.ram.stall = float(os.environ.get("BENCH_STALL", "0"))
    await reset(dut)
    beats = 2048
    await b.arm(0, 8 * beats)
    await b.stream.send(packet(beats))
    assert await b.status_after(clocks=100_000) & IDLE
    clocks = b.ram.edges[-1] - b.ram.edges[0] + 1
    with open(os.environ["BENCH_OUT"], "w", encoding="utf-8") as f:
        json.dump({"beats": beats, "clocks": clocks, "bursts": len(b.ram.bursts)}, f)
