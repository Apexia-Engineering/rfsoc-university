# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F3 module 7: random traffic for sync_fifo, many seeds in one simulation.

Starting a simulator takes about a second. 200 clocks of traffic take a few milliseconds. So one run
goes through a whole range of seeds, with a reset between them, and reports every seed that failed.
Each seed has its own generator, so a seed does the same thing alone as in the middle of a range.
"""
import os
import random
from collections import deque

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge

CLOCKS = 200
WRITE, READ = 0.55, 0.60                         # the chance, each clock, of trying to write and to read


async def one_seed(dut, seed, depth):
    """200 clocks of random traffic against a model. Returns None, or what went wrong."""
    rng = random.Random(seed)
    dut.rst.value, dut.wr.value, dut.rd.value = 1, 0, 0
    await RisingEdge(dut.clk)
    await RisingEdge(dut.clk)
    dut.rst.value = 0
    await RisingEdge(dut.clk)

    inside = deque()                             # what the FIFO must hold, oldest first
    wr = rd = din = 0
    for clock in range(CLOCKS):
        full, empty = dut.full.value == 1, dut.empty.value == 1
        if full != (len(inside) == depth) or empty != (not inside):
            return f"clock {clock}: full={full:d} empty={empty:d} with {len(inside)} words inside"
        if inside and dut.dout.value.to_unsigned() != inside[0]:
            return f"clock {clock}: dout=0x{dut.dout.value.to_unsigned():02X}, expected 0x{inside[0]:02X}"
        taken, accepted = rd and not empty, wr and not full
        if taken:
            inside.popleft()
        if accepted:
            inside.append(din)
        wr, rd, din = rng.random() < WRITE, rng.random() < READ, rng.getrandbits(8)
        dut.wr.value, dut.rd.value, dut.din.value = wr, rd, din
        await RisingEdge(dut.clk)
    return None


@cocotb.test()
async def seeds(dut):
    first, last = (int(s) for s in os.environ.get("SEEDS", "1:200").split(":"))
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    depth = int(dut.DEPTH.value)
    failed = []
    for seed in range(first, last + 1):
        wrong = await one_seed(dut, seed, depth)
        if wrong:
            failed.append(seed)
            print(f"SEED {seed} FAILS at {wrong}")
    n = last - first + 1
    print(f"SEEDS {n} run, {len(failed)} failed" + (f", the first was {failed[0]}" if failed else ""))
    assert not failed, f"{len(failed)} of {n} seeds failed: {failed[:10]}"
