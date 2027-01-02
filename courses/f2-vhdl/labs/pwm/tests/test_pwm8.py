# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F2 module 11: pwm8 duty cycles, and changes that land only between periods."""
from __future__ import annotations

from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, ReadOnly, RisingEdge

import f2lab

LAB = Path(__file__).resolve().parent.parent
PERIOD = 256


async def start(dut) -> None:
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.rst.value = 1
    dut.duty.value = 0
    await ClockCycles(dut.clk, 2)
    await FallingEdge(dut.clk)
    dut.rst.value = 0


async def sample(dut, cycles: int) -> list[int]:
    out = []
    for _ in range(cycles):
        await RisingEdge(dut.clk)
        await ReadOnly()
        out.append(int(dut.pwm.value))
    await FallingEdge(dut.clk)
    return out


def periods(wave: list[int]) -> list[int]:
    """High time of each whole period, splitting the wave at each rising pwm edge."""
    rises = [i for i in range(1, len(wave)) if wave[i] and not wave[i - 1]]
    return [sum(wave[a:b]) for a, b in zip(rises, rises[1:])]


@cocotb.test()
async def duty_sets_high_time(dut):
    """For each duty value the output is high for exactly that many cycles per period."""
    await start(dut)
    for duty in (1, 2, 64, 128, 200, 255):
        dut.duty.value = duty
        wave = await sample(dut, 4 * PERIOD)
        highs = periods(wave)
        assert highs and set(highs[1:]) == {duty}, f"duty={duty}: high times per period {highs}"
        rises = [i for i in range(1, len(wave)) if wave[i] and not wave[i - 1]]
        assert all(b - a == PERIOD for a, b in zip(rises, rises[1:])), f"duty={duty}: period is not {PERIOD} cycles"


@cocotb.test()
async def zero_duty_is_always_low(dut):
    """duty = 0 keeps pwm low for whole periods."""
    await start(dut)
    dut.duty.value = 0
    wave = await sample(dut, 3 * PERIOD)
    assert sum(wave) == 0, "pwm went high with duty = 0"


@cocotb.test()
async def changes_wait_for_the_period_end(dut):
    """Changing duty in the middle of a period never makes a period that is neither old nor new."""
    await start(dut)
    dut.duty.value = 100
    await sample(dut, 3 * PERIOD)
    wave = []
    for duty in (30, 220, 0, 7, 180):  # to and from 0, where loading duty_q a cycle late shows
        wave += await sample(dut, PERIOD // 3)  # change part-way through a period
        dut.duty.value = duty
        wave += await sample(dut, 2 * PERIOD)
    for high in periods(wave):
        assert high in (100, 30, 220, 7, 180), f"a period was high for {high} cycles: a duty change landed mid-period"


def test_pwm8() -> None:
    f2lab.run(LAB, ["pwm8.vhd"], "pwm8", "test_pwm8")
