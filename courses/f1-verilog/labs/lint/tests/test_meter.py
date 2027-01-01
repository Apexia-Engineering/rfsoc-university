# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F1 module 10: one test per line of meter's specification, then random samples, then lint."""
from __future__ import annotations

import re
from pathlib import Path

import cocotb
import numpy as np
import pytest

import f1lab
from f1lab import settle, start, tick, uint

LAB = Path(__file__).resolve().parent.parent


def want_level(x: int, offset: int, gain: int) -> tuple[int, int]:
    raw = abs(x - offset) * 2**gain
    return min(raw, 4095), int(raw > 4095)


async def check_level(dut, x: int, offset: int, gain: int) -> None:
    await settle(dut, x=x, offset=offset, gain=gain)
    level, clipped = want_level(x, offset, gain)
    where = f"x={x}, offset={offset}, gain={gain}"
    assert uint(dut.level) == level, f"{where}: level should be {level}, got {uint(dut.level)}"
    assert uint(dut.clipped) == clipped, f"{where}: clipped should be {clipped}, got {uint(dut.clipped)}"


@cocotb.test()
async def a_small_positive_sample(dut):
    """The sample everyone tries first."""
    await start(dut, in_valid=0, x=0, offset=0, gain=0)
    await check_level(dut, x=100, offset=0, gain=0)
    await check_level(dut, x=100, offset=40, gain=1)


@cocotb.test()
async def negative_samples(dut):
    await start(dut, in_valid=0, x=0, offset=0, gain=0)
    for x, offset in ((-5, 0), (10, 30), (-2048, 0), (-2048, 2047), (2047, 0)):
        await check_level(dut, x=x, offset=offset, gain=0)


@cocotb.test()
async def gain_clips_and_never_wraps(dut):
    await start(dut, in_valid=0, x=0, offset=0, gain=0)
    for x in (1023, 1024, 1500, 2047):
        for gain in (0, 1, 2):
            await check_level(dut, x=x, offset=0, gain=gain)


@cocotb.test()
async def every_gain_setting(dut):
    await start(dut, in_valid=0, x=0, offset=0, gain=0)
    for gain in (0, 3, 1, 3, 2, 3):
        await check_level(dut, x=7, offset=0, gain=gain)


@cocotb.test()
async def peak_new_peak_and_count(dut):
    """Random samples with gaps, against a model that is four lines long."""
    await start(dut, in_valid=0, x=0, offset=0, gain=0)
    rng = np.random.default_rng(10)
    peak = count = 0
    for k in range(600):
        if k == 300:
            await tick(dut, rst=1, x=2047, in_valid=1)  # a big sample in the clock of the reset
            peak = count = 0
            after = (uint(dut.peak), uint(dut.new_peak), uint(dut.count))
            assert after == (0, 0, 0), f"after a reset (peak, new_peak, count) is {after}: all three must be 0"
        size = 20 + 3 * (k % 300)  # the range grows, so new peaks keep coming
        x, valid = int(rng.integers(0, size)), int(rng.random() < 0.7)
        await tick(dut, rst=0, x=x, offset=0, gain=0, in_valid=valid)
        new = int(bool(valid) and x > peak)
        peak, count = (x if new else peak), count + valid
        assert uint(dut.peak) == peak, f"sample {k}: peak should be {peak}, got {uint(dut.peak)}"
        assert uint(dut.new_peak) == new, f"sample {k}: new_peak should be {new}, got {uint(dut.new_peak)}"
        assert uint(dut.count) == count, f"sample {k}: count should be {count}, got {uint(dut.count)}"


@cocotb.test()
async def random_levels(dut):
    await start(dut, in_valid=0, x=0, offset=0, gain=0)
    rng = np.random.default_rng(11)
    for _ in range(2000):
        await check_level(dut, int(rng.integers(-2048, 2048)), int(rng.integers(0, 2048)), int(rng.integers(0, 4)))


CASES = ["a_small_positive_sample", "negative_samples", "gain_clips_and_never_wraps", "every_gain_setting",
         "peak_new_peak_and_count", "random_levels"]


@pytest.mark.parametrize("case", CASES)
def test_meter(case: str) -> None:
    f1lab.run(LAB, ["meter.sv"], "meter", "test_meter", tag=case, testcase=case)


def test_lint_is_clean(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(LAB)
    said = f1lab.lint([f1lab.source(LAB, "meter.sv")], "meter")
    assert not said, f"Verilator still has something to say:\n{said}"


def test_every_waiver_has_a_reason() -> None:
    """A lint_off needs a comment on the line above that says why, and may cover one warning."""
    lines = f1lab.source(LAB, "meter.sv").read_text(encoding="utf-8").splitlines()
    for i, line in enumerate(lines):
        if "lint_off" in line:
            assert i and re.search(r"//\s*\w+\W+\w+\W+\w+", lines[i - 1]) and "verilator" not in lines[i - 1], (
                f"line {i + 1}: a waiver with no reason above it: {line.strip()}"
            )
            assert re.fullmatch(r"\s*(//|/\*)\s*verilator lint_off [A-Z]+\s*(\*/)?\s*", line), f"line {i + 1}: waive one warning by name"
