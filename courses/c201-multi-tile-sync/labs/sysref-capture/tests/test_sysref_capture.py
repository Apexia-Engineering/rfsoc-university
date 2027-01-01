# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""201 module 2: on which fabric clock does SYSREF arrive, power-up after power-up?

An RTL simulator has no setup or hold time: its flip-flops always decide cleanly. So the test bench
does the deciding. APERTURE_PS is the instant, relative to the clock edge, before which a change of D
is still caught. The bench moves every SYSREF edge by that much and lets the ideal flip-flop do the rest.
"""
from __future__ import annotations

import os
import random
from collections import Counter

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge, Timer

import c201lab

CLK_PS = 2000  # 500 MHz PL clock, as in the open MTS designs
WORDS = 100  # SYSREF period in clocks: 5 MHz
APERTURE_PS = -340  # ASSUMED, inside PG269's example window of -965 to +285 ps
SAFE_PS = 660  # middle of the safe region
EDGE_PS = CLK_PS + APERTURE_PS  # 1660: arrives exactly where the flip-flop decides


async def power_ups(dut, boots: int, arrival: float, wander: float, jitter: float, seed: int = 1, edges: int = 3) -> list[list[int]]:
    """For each power-up, the clock number (0 to WORDS-1) of several rising edges of user_sysref."""
    rng = random.Random(seed)
    cocotb.start_soon(Clock(dut.pl_clk, CLK_PS, unit="ps").start())
    cocotb.start_soon(Clock(dut.fab_clk, CLK_PS, unit="ps").start())
    dut.sysref_in.value = 0
    seen = []
    for _ in range(4):
        await RisingEdge(dut.fab_clk)
    for _ in range(boots):
        offset = arrival + rng.gauss(0, wander)
        found: list[int] = []
        done = [False]

        async def watch():
            """Count clocks from the edge where this boot's first SYSREF nominally starts."""
            n = 0
            while not done[0]:
                await FallingEdge(dut.fab_clk)
                if int(dut.sysref_rise.value):
                    found.append(n % WORDS)
                n += 1

        await RisingEdge(dut.pl_clk)  # time zero of this power-up
        watcher = cocotb.start_soon(watch())
        for _ in range(edges):
            shift = min(max(offset + rng.gauss(0, jitter) - APERTURE_PS, 1.0), 2 * CLK_PS - 1.0)
            await Timer(round(shift), unit="ps")
            dut.sysref_in.value = 1
            await Timer(CLK_PS * WORDS // 2, unit="ps")
            dut.sysref_in.value = 0
            await Timer(CLK_PS * WORDS - CLK_PS * WORDS // 2 - round(shift), unit="ps")
        done[0] = True
        await watcher
        seen.append(found)
        await Timer(100, unit="ps")
    return seen


def show(dut, title, seen):
    c = Counter(v for s in seen for v in s)
    dut._log.info("%s: SYSREF seen on clock %s", title, dict(sorted(c.items())))


@cocotb.test()
async def safe_arrival_always_lands_on_the_same_clock(dut):
    seen = await power_ups(dut, 60, SAFE_PS, wander=60, jitter=3)
    show(dut, "safe", seen)
    assert len({v for s in seen for v in s}) == 1


@cocotb.test()
async def marginal_arrival_jumps_one_clock_between_power_ups(dut):
    seen = await power_ups(dut, 60, EDGE_PS, wander=60, jitter=0)
    show(dut, "marginal", seen)
    values = sorted({v for s in seen for v in s})
    assert len(values) == 2 and values[1] - values[0] == 1
    assert all(len(set(s)) == 1 for s in seen), "no edge jitter: steady within a power-up"


@cocotb.test()
async def jitter_makes_it_flicker_within_one_power_up(dut):
    seen = await power_ups(dut, 30, EDGE_PS, wander=0, jitter=20, edges=6)
    show(dut, "flicker", seen)
    assert any(len(set(s)) == 2 for s in seen)


@pytest.mark.parametrize("hdl", c201lab.hdls())
@pytest.mark.parametrize("stages", [2, 4])
def test_sysref_capture(hdl, stages):
    """With 4 stages the answers are the same two clocks apart: more registers do not add certainty."""
    c201lab.run(__file__, hdl, ["sysref_capture"], "sysref_capture", "test_sysref_capture",
                parameters={"FAB_STAGES": stages}, tag=f"stages{stages}", extra_env={"STAGES": str(stages)})


if os.environ.get("STAGES"):
    cocotb.log.info("FAB_STAGES = %s", os.environ["STAGES"])
