# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Both FIFOs against a Python queue, and the depth sums against a clock-by-clock run."""
from __future__ import annotations

import random
import sys
from collections import deque
from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, Timer

import f7lab

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import fifo_depth  # noqa: E402


@cocotb.test()
async def sync_matches_a_queue(dut):
    """Fill it, overfill it, drain it, overdrain it, then random traffic at four mixes of rates."""
    depth, width = (1 << len(dut.level)) >> 1, len(dut.din)
    rng = random.Random(11)
    cocotb.start_soon(Clock(dut.clk, 4, unit="ns").start())
    dut.rst.value, dut.wr_en.value, dut.rd_en.value, dut.din.value = 1, 0, 0, 0
    await FallingEdge(dut.clk)
    await FallingEdge(dut.clk)
    dut.rst.value = 0
    phases = [(1.0, 0.0, depth + 3), (0.0, 1.0, depth + 3), (0.9, 0.5, 200), (0.5, 0.9, 200), (1.0, 1.0, 50)]
    q: deque[int] = deque()
    n = 0
    for p_write, p_read, clocks in phases:
        for _ in range(clocks):
            n += 1
            assert int(dut.level.value) == len(q), f"clock {n}: level = {int(dut.level.value)}, expected {len(q)}"
            assert int(dut.full.value) == (len(q) == depth), f"clock {n}: full is wrong with {len(q)} of {depth} words inside"
            assert int(dut.empty.value) == (not q), f"clock {n}: empty is wrong with {len(q)} words inside"
            if q:
                assert int(dut.dout.value) == q[0], f"clock {n}: dout = {int(dut.dout.value):#x}, expected {q[0]:#x}"
            wr, rd, d = rng.random() < p_write, rng.random() < p_read, rng.randrange(1 << width)
            dut.wr_en.value, dut.rd_en.value, dut.din.value = int(wr), int(rd), d
            room = len(q) < depth
            if rd and q:
                q.popleft()
            if wr and room:
                q.append(d)
            await FallingEdge(dut.clk)


@cocotb.test()
async def async_loses_nothing(dut):
    """Two unrelated clocks. Everything written comes out once, in order, whichever side is faster."""
    wr_ps, rd_ps = (3300, 4070) if int(cocotb.top.ADDR_WIDTH.value) == 4 else (4070, 3300)
    width, count = len(dut.din), 600
    rng = random.Random(12)
    dut.wr_en.value, dut.rd_en.value, dut.din.value = 0, 0, 0
    cocotb.start_soon(Clock(dut.wr_clk, wr_ps, unit="ps").start())
    cocotb.start_soon(Clock(dut.rd_clk, rd_ps, unit="ps").start())
    await Timer(50, unit="ns")
    words = [rng.randrange(1 << width) for _ in range(count)]

    async def writer():
        sent = 0
        while sent < count:
            await FallingEdge(dut.wr_clk)
            go = rng.randrange(8) != 0 and not int(dut.full.value)
            dut.wr_en.value, dut.din.value = int(go), words[sent]
            sent += go
        await FallingEdge(dut.wr_clk)
        dut.wr_en.value = 0

    cocotb.start_soon(writer())
    got = []
    for _ in range(20 * count):
        await FallingEdge(dut.rd_clk)
        go = rng.randrange(8) != 0 and not int(dut.empty.value)
        dut.rd_en.value = int(go)
        if go:
            got.append(int(dut.dout.value))
        if len(got) == count:
            break
    assert got == words, f"{len(got)} of {count} words came out, or they came out wrong"


@pytest.mark.parametrize("hdl", f7lab.languages())
def test_fifo_sync(hdl):
    f7lab.run(LAB, hdl, ["fifo_sync"], "fifo_sync", "test_fifo", {"WIDTH": 16, "ADDR_WIDTH": 3}, testcase="sync_matches_a_queue")


@pytest.mark.parametrize("hdl", f7lab.languages())
@pytest.mark.parametrize("addr_width", [3, 4])
def test_fifo_async(hdl, addr_width):
    f7lab.run(LAB, hdl, ["fifo_async"], "fifo_async", "test_fifo", {"WIDTH": 16, "ADDR_WIDTH": addr_width},
              testcase="async_loses_nothing")


@pytest.mark.parametrize(("words", "write", "read"), [(1024, 307.2, 245.76), (1000, 100, 80), (256, 307.2, 122.88), (64, 200, 200)])
def test_burst_sum_matches_a_run(words, write, read):
    """The sum and the run agree to within the one word the reader may be waiting for."""
    assert abs(fifo_depth.simulate(words, write, read) - fifo_depth.burst_depth(words, write, read)) <= 1


def test_latency_adds_depth():
    assert fifo_depth.simulate(1000, 100, 80, latency=10) - fifo_depth.simulate(1000, 100, 80) in range(7, 11)


def test_drift():
    assert fifo_depth.drift_rate(1, 245.76) == pytest.approx(245.76)
