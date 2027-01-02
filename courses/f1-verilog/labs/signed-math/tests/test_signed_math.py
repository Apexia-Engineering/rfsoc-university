# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F1 module 5: avg2 on a grid that covers every corner, and gain against the NumPy model."""
from __future__ import annotations

import sys
from pathlib import Path

import cocotb
import numpy as np
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

import f1lab
from f1lab import settle, sint, tick

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import gain_model  # noqa: E402


@cocotb.test()
async def average_of_every_kind_of_pair(dut):
    """Every fifth value from -128 to 127, and both ends: about 2,800 pairs."""
    values = sorted({*range(-128, 128, 5), -1, 0, 1, 126, 127})
    for a in values:
        for b in values:
            await settle(dut, a=a, b=b)
            want = (a + b) >> 1  # Python's >> on a negative number also rounds down
            assert sint(dut.y) == want, f"average of {a} and {b}: y={sint(dut.y)}, expected {want}"


async def compare(dut, x: np.ndarray, g: np.ndarray) -> None:
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    await FallingEdge(dut.clk)
    for xi, gi, want in zip(x.tolist(), g.tolist(), gain_model.gain(x, g).tolist()):
        await tick(dut, x=xi, g=gi)
        got = sint(dut.y)
        assert got == want, f"x={xi} g={gi / 16384:+.4f} ({gi}): y={got}, NumPy says {want}"


@cocotb.test()
async def gain_of_one(dut):
    """1,000 random samples through a gain of exactly 1.0. The starter passes this one."""
    x = np.random.default_rng(51).integers(-32768, 32768, 1000)
    await compare(dut, x, np.full(1000, 16384))


@cocotb.test()
async def negative_samples_and_gains(dut):
    """Gains that are exact powers of two, so that there is nothing to round. Only signs matter."""
    rng = np.random.default_rng(52)
    x = rng.integers(-4096, 4096, 1000) * 4
    await compare(dut, x, rng.choice([8192, 4096, -4096, -8192, -16384], 1000))


@cocotb.test()
async def rounds_to_nearest(dut):
    """Small gains, where truncation would be one step low about half the time. Then exact ties:
    at a gain of 0.5 every odd sample lies half-way between two steps, and has to go up."""
    rng = np.random.default_rng(53)
    x, g = rng.integers(0, 32768, 1000), rng.integers(0, 16384, 1000)
    ties = np.array([1, 3, 5, 32767, -1, -3, -5, -32767])
    await compare(dut, np.concatenate([x, ties]), np.concatenate([g, np.full(len(ties), 8192)]))


@cocotb.test()
async def holds_at_full_scale(dut):
    """Large gains. The result must stop at the ends of the range."""
    rng = np.random.default_rng(54)
    x = np.concatenate([[32767, 32767, -32768, -32768, 16384], rng.integers(-32768, 32768, 1000)])
    g = np.concatenate([[32767, -32768, 32767, -32768, 32767], rng.integers(-32768, 32768, 1000)])
    await compare(dut, x, g)


def test_avg2() -> None:
    f1lab.run(LAB, ["avg2.sv"], "avg2", "test_signed_math", testcase="average_of_every_kind_of_pair")


def test_gain() -> None:
    f1lab.run(
        LAB, ["gain.sv"], "gain", "test_signed_math",
        testcase=["gain_of_one", "negative_samples_and_gains", "rounds_to_nearest", "holds_at_full_scale"],
    )


def test_one_dsp_slice() -> None:
    """A 16 by 16 multiplication fits into one DSP slice."""
    c = f1lab.cost([f1lab.source(LAB, "gain.sv")], "gain")
    if c is None:
        pytest.skip("Yosys is not installed: pip install yowasp-yosys")
    assert c["dsp"] == 1, f1lab.describe(c)
