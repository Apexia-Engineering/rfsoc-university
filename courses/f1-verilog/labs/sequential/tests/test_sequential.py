# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F1 module 4: shift3 delays by exactly three clocks, and period_meter counts exactly."""
from __future__ import annotations

import random
from pathlib import Path

import cocotb
import pytest

import f1lab
from f1lab import start, tick, uint

LAB = Path(__file__).resolve().parent.parent


@cocotb.test()
async def three_clocks_late(dut):
    """200 random bits come out unchanged, three clocks later."""
    rng = random.Random(4)
    await start(dut, d=0)
    sent = [0, 0, 0]
    for k in range(200):
        sent.append(rng.randrange(2))
        await tick(dut, d=sent[-1])
        want = sent[-3]
        assert uint(dut.q) == want, f"bit {k}: q={uint(dut.q)}, expected {want}. The last three d were {sent[-3:]}"


async def wave(dut, periods: list[int], limit: int) -> None:
    """Send one rising edge, then one more after each period, and check every reading.
    Between two readings, period has to keep the value it had."""
    readings, shown = 0, None
    await tick(dut, sig=0)
    for k, p in enumerate([*periods, 2]):
        high = max(1, p // 3)
        for c in range(p):
            await tick(dut, sig=int(c < high))
            expect_valid = c == 0 and k > 0
            assert uint(dut.valid) == expect_valid, (
                f"clock {c} of period {k}: valid={uint(dut.valid)}, expected {int(expect_valid)}"
            )
            if expect_valid:
                want = min(periods[k - 1], limit)
                assert uint(dut.period) == want, f"sig repeats every {periods[k - 1]} clocks: period={uint(dut.period)}, expected {want}"
                readings, shown = readings + 1, want
            elif shown is not None:
                assert uint(dut.period) == shown, f"clock {c} of period {k}: period moved to {uint(dut.period)} with valid low. It must keep {shown}"
    assert readings == len(periods)


@cocotb.test()
async def counts_every_clock(dut):
    """Steady signals first, where an error of one is easy to see, then a random mix."""
    rng = random.Random(4)
    await start(dut, sig=0)
    await wave(dut, [5, 5, 5, 2, 2, 2, 100, 100] + [rng.randrange(2, 60) for _ in range(40)], 65535)


@cocotb.test()
async def high_during_reset_is_not_an_edge(dut):
    """sig is already high when reset ends. The first real edge comes 6 clocks later."""
    await start(dut, sig=1)
    for _ in range(4):
        await tick(dut, sig=1)
        assert uint(dut.valid) == 0
    await tick(dut, sig=0)
    for c in range(7):
        await tick(dut, sig=int(c < 3))
        assert uint(dut.valid) == 0, "only one edge so far, so there is nothing to report yet"
    await tick(dut, sig=1)
    assert uint(dut.valid) == 1 and uint(dut.period) == 7, f"valid={uint(dut.valid)} period={uint(dut.period)}, expected 1 and 7"


@cocotb.test()
async def reset_in_the_middle(dut):
    """A reset while counting forgets the edge that came before it."""
    await start(dut, sig=0)
    await wave(dut, [9, 9], 65535)
    await tick(dut, rst=1, sig=0)
    dut.rst.value = 0
    await wave(dut, [4, 4, 4], 65535)


@cocotb.test()
async def stops_at_all_ones(dut):
    """With 6 bits, a period of 80 clocks reads 63, not 80 - 64 = 16."""
    await start(dut, sig=0)
    await wave(dut, [62, 63, 64, 80, 10], 63)


def test_shift3() -> None:
    f1lab.run(LAB, ["shift3.sv"], "shift3", "test_sequential", testcase="three_clocks_late")


def test_period_meter() -> None:
    f1lab.run(
        LAB, ["period_meter.sv"], "period_meter", "test_sequential",
        testcase=["counts_every_clock", "high_during_reset_is_not_an_edge", "reset_in_the_middle"],
    )


def test_period_meter_6_bits() -> None:
    f1lab.run(
        LAB, ["period_meter.sv"], "period_meter", "test_sequential",
        parameters={"BITS": 6}, tag="period_meter_6", testcase="stops_at_all_ones",
    )


def test_flip_flops() -> None:
    """3 for shift3, and 2 x 16 + 3 for period_meter: count, period, sig_q, running and valid."""
    names = ["shift3", "period_meter"]
    c = f1lab.costs([f1lab.source(LAB, f"{n}.sv") for n in names], names)
    if c is None:
        pytest.skip("Yosys is not installed: pip install yowasp-yosys")
    assert c["shift3"]["ffs"] == 3, f"shift3: {f1lab.describe(c['shift3'])}"
    assert c["period_meter"]["ffs"] == 35, f"period_meter: {f1lab.describe(c['period_meter'])}"
