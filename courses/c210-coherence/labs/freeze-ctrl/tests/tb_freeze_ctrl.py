# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""cocotb checks on freeze_ctrl. They test the rules, with a few cycles of slack for your registers."""
import os
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge

N_CH = int(os.environ["N_CH"])
HOLD = int(os.environ["HOLD"])
DWELL = int(os.environ["DWELL"])
ALL = (1 << N_CH) - 1
SLACK = 5            # two flops of synchronizer and the registers after them


async def start(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.rst.value = 1
    dut.sig_det.value = 0
    dut.force_frz.value = 0
    for _ in range(3):
        await FallingEdge(dut.clk)
    dut.rst.value = 0


async def watch(dut, cycles, drive=None):
    """Run for some cycles and return freeze on each. Every bit must agree on every cycle."""
    seen = []
    for i in range(cycles):
        if drive:
            drive(i)
        await RisingEdge(dut.clk)
        await FallingEdge(dut.clk)
        v = int(dut.freeze.value)
        assert v in (0, ALL), f"channels disagree: freeze = {v:0{N_CH}b}"
        seen.append(1 if v else 0)
    return seen


@cocotb.test()
async def frozen_out_of_reset_until_everyone_has_signal(dut):
    await start(dut)
    assert all(await watch(dut, 2 * HOLD)), "must stay frozen while there is no signal"
    dut.sig_det.value = ALL & ~1                       # all but channel 0
    assert all(await watch(dut, 2 * HOLD)), "one silent channel keeps the whole group frozen"
    dut.sig_det.value = ALL
    seen = await watch(dut, DWELL + 2 * SLACK)
    assert seen[-1] == 0, "with signal on every channel the group must learn"


@cocotb.test()
async def short_gaps_are_ignored_and_long_ones_freeze(dut):
    await start(dut)
    dut.sig_det.value = ALL
    await watch(dut, DWELL + 2 * SLACK)
    dut.sig_det.value = ALL & ~2
    assert not any(await watch(dut, HOLD - SLACK)), "froze before HOLD cycles of quiet"
    dut.sig_det.value = ALL
    assert not any(await watch(dut, 2 * HOLD)), "a gap shorter than HOLD must not freeze anything"
    dut.sig_det.value = ALL & ~2
    seen = await watch(dut, HOLD + SLACK)
    assert seen[-1] == 1, "a gap longer than HOLD must freeze the group"
    assert seen.index(1) >= HOLD - 1, "froze too early"


@cocotb.test()
async def force_freezes_and_releases(dut):
    await start(dut)
    dut.sig_det.value = ALL
    await watch(dut, 2 * DWELL + 2 * SLACK)
    dut.force_frz.value = 1
    seen = await watch(dut, SLACK)
    assert seen[-1] == 1, "force_frz must freeze the group at once"
    await watch(dut, 2 * DWELL)
    dut.force_frz.value = 0
    assert (await watch(dut, SLACK))[-1] == 0


@cocotb.test()
async def never_two_changes_within_dwell(dut):
    await start(dut)
    rng = random.Random(1)

    def chatter(i):
        if rng.random() < 0.08:
            dut.sig_det.value = ALL if rng.random() < 0.6 else rng.randrange(ALL)
        if rng.random() < 0.05:
            dut.force_frz.value = rng.randrange(2)

    seen = await watch(dut, 60 * DWELL, chatter)
    edges = [i for i in range(1, len(seen)) if seen[i] != seen[i - 1]]
    assert len(edges) > 10, "the test needs changes to check"
    gaps = [b - a for a, b in zip(edges, edges[1:])]
    assert min(gaps) >= DWELL, f"two changes {min(gaps)} cycles apart; the rule is {DWELL}"
