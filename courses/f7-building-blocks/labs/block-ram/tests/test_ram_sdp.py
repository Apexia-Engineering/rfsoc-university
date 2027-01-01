# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""ram_sdp against a Python model: two clocks of read latency, old data on a collision, no clearing."""
from __future__ import annotations

import random
import sys
from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

import f7lab

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import bram_count  # noqa: E402


@cocotb.test()
async def reads_take_two_clocks(dut):
    """Random writes and reads every clock. Half the reads hit the address being written."""
    words, mask = 1 << len(dut.waddr), (1 << len(dut.wdata)) - 1
    rng = random.Random(3)
    mem = [0] * words
    cocotb.start_soon(Clock(dut.clk, 4, unit="ns").start())
    dut.rst.value, dut.we.value, dut.waddr.value, dut.wdata.value, dut.raddr.value = 0, 0, 0, 0, 0
    await FallingEdge(dut.clk)
    await FallingEdge(dut.clk)
    stage1 = stage2 = 0  # the model: the RAM's read, then the output register
    for n in range(600):
        rst = int(n == 400)
        we, wa, wd = rng.randrange(2), rng.randrange(min(words, 16)), rng.randrange(mask + 1)
        ra = wa if rng.randrange(2) else rng.randrange(min(words, 16))
        dut.rst.value, dut.we.value, dut.waddr.value, dut.wdata.value, dut.raddr.value = rst, we, wa, wd, ra
        stage2 = 0 if rst else stage1
        stage1 = mem[ra]
        if we:
            mem[wa] = wd
        await FallingEdge(dut.clk)
        got = dut.rdata.value
        assert got.is_resolvable and int(got) == stage2, (
            f"clock {n}: rdata = {got}, expected {stage2:#x}. Count the clocks from raddr to rdata: it should be two")


@pytest.mark.parametrize("hdl", f7lab.languages())
def test_ram_sdp(hdl):
    f7lab.run(LAB, hdl, ["ram_sdp"], "ram_sdp", "test_ram_sdp", {"WIDTH": 32, "ADDR_WIDTH": 6})


@pytest.mark.skipif(f7lab.yosys_command() is None, reason="needs Yosys: pip install yowasp-yosys")
def test_it_is_one_block_ram():
    """1024 x 32 must become one 36 Kb block, not registers."""
    r = f7lab.resources(LAB, f7lab.languages()[-1], ["ram_sdp"], "ram_sdp", {"WIDTH": 32, "ADDR_WIDTH": 10})
    assert r["bram"] == 1 and r["ff"] <= 33, f"expected one block RAM, got {r}"


@pytest.mark.parametrize(
    ("depth", "width", "true_dual", "blocks"),
    [(1024, 36, False, 1), (1024, 37, False, 1.5), (1025, 36, False, 1.5), (512, 72, False, 1), (512, 72, True, 2),
     (512, 36, False, 0.5), (1024, 18, True, 0.5), (4096, 32, False, 4), (32768, 1, True, 1)],
)
def test_count_by_hand(depth, width, true_dual, blocks):
    assert bram_count.bram(depth, width, true_dual)[0] == blocks
