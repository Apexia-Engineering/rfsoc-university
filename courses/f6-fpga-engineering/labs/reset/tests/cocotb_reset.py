# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Let go of the reset at random moments and see whether the state machine survives."""
from __future__ import annotations

import os
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge, Timer
from cocotb.utils import get_sim_time

PERIOD = 10_000      # ps
STAGES = 4


@cocotb.test()
async def random_release(dut):
    """1,000 resets. After each, exactly one of the four state bits may be high."""
    rng = random.Random(15)
    cocotb.start_soon(Clock(dut.clk, PERIOD, unit="ps").start())
    dead = 0
    tries = 1000
    for _ in range(tries):
        dut.arst.value = 1
        await Timer(rng.randrange(25_000, 45_000), unit="ps")
        dut.arst.value = 0
        for _ in range(STAGES + 6):
            await FallingEdge(dut.clk)
        dead += bin(int(dut.state.value)).count("1") != 1
    text = f"{dead} of {tries} resets left the state machine with no state or two"
    print(text, flush=True)
    assert dead == 0, text


@cocotb.test()
async def release_is_on_an_edge(dut):
    """rst rises with arst, clock or no clock, and falls just after the fourth rising edge."""
    rng = random.Random(16)
    dut.clk.value = 0
    dut.arst.value = 0
    await Timer(1, unit="ns")
    dut.arst.value = 1                            # the clock has not started yet
    await Timer(1, unit="ns")
    assert int(dut.rst.value) == 1, "no clock yet, and the reset did not get through"
    cocotb.start_soon(Clock(dut.clk, PERIOD, unit="ps").start())
    for _ in range(40):
        dut.arst.value = 1
        await Timer(rng.randrange(20_100, 29_900), unit="ps")
        assert int(dut.rst.value) == 1
        dut.arst.value = 0
        edges = 0
        while True:
            await RisingEdge(dut.clk)
            edges += 1
            edge = get_sim_time("ps")
            await Timer(10, unit="ps")
            if int(dut.rst.value) == 0:
                break
            assert edges < 10, "rst never falls"
        assert edges == STAGES, f"rst fell {edges} edges after arst, at {get_sim_time('ps') - edge} ps past the edge"


@cocotb.test()
async def reset_at_power_on(dut):
    """arst never moves. rst must still be high for the first clocks after configuration."""
    dut.arst.value = 0
    dut.clk.value = 0
    await Timer(1, unit="ns")
    assert dut.rst.value.is_resolvable and int(dut.rst.value) == 1, "rst should be high when the FPGA wakes up"
    cocotb.start_soon(Clock(dut.clk, PERIOD, unit="ps").start())
    for _ in range(STAGES):
        assert int(dut.rst.value) == 1
        await FallingEdge(dut.clk)
    await FallingEdge(dut.clk)
    assert int(dut.rst.value) == 0
