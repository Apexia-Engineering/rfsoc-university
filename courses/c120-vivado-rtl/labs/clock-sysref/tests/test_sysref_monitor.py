# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""sysref_monitor with a clean SYSREF, and with one whose edge lands on the clock edge."""
from __future__ import annotations

import random
from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, Timer

import rflab

LAB = Path(__file__).resolve().parent.parent
CLOCK_PS, PERIOD = 3256, 40                     # 307.2 MHz, and 7.68 MHz is 40 clocks


async def sysref_source(dut, offset_ps, jitter_ps, seed=1):
    """Rising edges offset_ps after a clock edge, each moved by up to jitter_ps."""
    rng, now = random.Random(seed), 0
    for k in range(1, 10_000):
        for at in (k * PERIOD, k * PERIOD + PERIOD // 2):
            t = at * CLOCK_PS + offset_ps + rng.randint(-jitter_ps, jitter_ps)
            await Timer(t - now, unit="ps")
            now = t
            dut.sysref.value = int(at == k * PERIOD)


async def run(dut, offset_ps, jitter_ps, edges):
    """Returns (period, steady) after each rising edge the monitor saw."""
    dut.sysref.value, dut.aresetn.value = 0, 0
    cocotb.start_soon(Clock(dut.aclk, CLOCK_PS, unit="ps", period_high=CLOCK_PS // 2).start())
    cocotb.start_soon(sysref_source(dut, offset_ps, jitter_ps))
    for _ in range(4):
        await FallingEdge(dut.aclk)
    dut.aresetn.value = 1
    seen, last = [], 0
    while len(seen) < edges:
        await FallingEdge(dut.aclk)
        q = int(dut.sysref_q.value)
        if q and not last:
            await FallingEdge(dut.aclk)
            seen.append((int(dut.period.value), int(dut.steady.value)))
        last = q
    return seen


@cocotb.test()
async def clean(dut):
    seen = await run(dut, 1000, 100, 24)
    assert [p for p, _ in seen[1:]] == [PERIOD] * 23, f"periods {sorted({p for p, _ in seen[1:]})}, expected only {PERIOD}"
    when = [s for _, s in seen].index(1)
    assert when == 16, f"steady after {when} periods, expected 16"


@cocotb.test()
async def on_the_edge(dut):
    seen = await run(dut, 0, 200, 60)
    periods = [p for p, _ in seen[1:]]
    dut._log.info(f"PERIODS {periods[:24]}")
    assert set(periods) == {PERIOD - 1, PERIOD, PERIOD + 1}, f"periods {sorted(set(periods))}"
    run_len, last = 0, None
    for p, steady in seen[1:]:
        run_len = run_len + 1 if p == last else 1
        last = p
        assert steady == (run_len >= 16), f"steady is {steady} after {run_len} equal periods"


@pytest.mark.parametrize("hdl", rflab.languages())
def test_sysref_monitor(hdl):
    rflab.run(LAB, hdl, ["sysref_monitor"], "sysref_monitor", "test_sysref_monitor")
