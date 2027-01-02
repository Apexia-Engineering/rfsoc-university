# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""One set of tests for the RTL and for the gates. They know the specification, not the code."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer


async def start(dut):
    """Begin 200 ns in, as you should in Vivado: its gate models hold every register in reset for 100 ns."""
    cocotb.start_soon(Clock(dut.clk, 4, unit="ns").start())
    await Timer(200, "ns")


async def edge(dut):
    await RisingEdge(dut.clk)
    await Timer(1, "ns")


@cocotb.test()
async def grab_holds_the_first_value(dut):
    rng = random.Random(3)
    dut.strobe.value, dut.d.value = 0, 0
    await start(dut)
    for n in range(50):
        await edge(dut)
        first = rng.randrange(256)
        dut.strobe.value, dut.d.value = 1, first
        for _ in range(rng.randint(1, 4)):        # strobe stays high while d moves on
            await edge(dut)
            dut.d.value = rng.randrange(256)
        dut.strobe.value = 0
        for _ in range(3):
            await edge(dut)
            dut.d.value = rng.randrange(256)
        assert int(dut.q.value) == first, f"strobe {n}: q is {int(dut.q.value)}, expected {first}, the value when strobe rose"


@cocotb.test()
async def delay2_is_two_clocks(dut):
    rng = random.Random(4)
    dut.d.value = 0
    await start(dut)
    sent = []
    for n in range(200):
        await edge(dut)
        if n >= 3:
            got = int(dut.q.value)
            lag = next((k for k in range(1, 4) if sent[-k] == got), None)
            assert got == sent[-2], f"clock {n}: q is the input from {lag} clock(s) ago, expected 2"
        sent.append(rng.randrange(256))
        dut.d.value = sent[-1]
