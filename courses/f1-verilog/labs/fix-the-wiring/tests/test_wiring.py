# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F1 module 2: level_alarm against a Python model. Every wiring mistake shows up here."""
from __future__ import annotations

import random
from pathlib import Path

import cocotb

import f1lab
from f1lab import settle, start, tick, uint

LAB = Path(__file__).resolve().parent.parent
SOURCES = ["level_alarm.sv", "abs8.sv", "peak_hold.sv", "is_above.sv"]


@cocotb.test()
async def most_negative_sample(dut):
    """-128 has the size 128, one more than 7 bits can hold."""
    await start(dut, x=0, limit=127)
    await tick(dut, x=-128)
    assert uint(dut.peak) == 128, f"after x=-128, peak={uint(dut.peak)}, expected 128"
    assert uint(dut.alarm) == 1, "peak 128 is above limit 127, so alarm should be 1"


@cocotb.test()
async def quiet_below_the_limit(dut):
    """No alarm while the peak stays at or below the limit."""
    await start(dut, x=0, limit=50)
    for x in (10, -20, 50, -50, 0):
        await tick(dut, x=x)
        assert uint(dut.alarm) == 0, f"peak {uint(dut.peak)} is not above limit 50, so alarm should be 0"
    await tick(dut, x=-51)
    assert uint(dut.alarm) == 1, "peak 51 is above limit 50, so alarm should be 1"


@cocotb.test()
async def random_samples(dut):
    """Bursts of random samples with a reset and a new limit before each one."""
    rng = random.Random(2)
    await start(dut, x=0, limit=0)
    for _ in range(60):
        limit, peak = rng.randrange(140), 0
        await tick(dut, rst=1, limit=limit, x=rng.randrange(-128, 128))
        dut.rst.value = 0
        for _ in range(20):
            x = rng.randrange(-128, 128) // rng.choice((1, 2, 8))
            await settle(dut, x=x)
            await tick(dut)
            peak = max(peak, abs(x))
            assert uint(dut.peak) == peak, f"x={x}: peak={uint(dut.peak)}, expected {peak}"
            assert uint(dut.alarm) == (peak > limit), f"peak {peak}, limit {limit}: alarm={uint(dut.alarm)}"


def test_level_alarm() -> None:
    f1lab.run(LAB, SOURCES, "level_alarm", "test_wiring")
