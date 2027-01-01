# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 5: cordic_rot against cordic.py, and the accuracy the lesson quotes."""
from __future__ import annotations

import random
import sys
from pathlib import Path

import cocotb
import numpy as np
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

import f4lab

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import cordic  # noqa: E402

LATENCY = cordic.STAGES + 2


async def rotate(dut, samples: list[tuple[int, int, int]]) -> list[tuple[int, int]]:
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    out = []
    await FallingEdge(dut.clk)
    for x, y, p in [*samples, *[(0, 0, 0)] * (LATENCY - 1)]:
        dut.xi.value, dut.yi.value, dut.phase.value = x, y, p
        await FallingEdge(dut.clk)
        out.append((dut.xo.value, dut.yo.value))
    return [(a.to_signed(), b.to_signed()) for a, b in out[LATENCY - 1 :]]


def compare(got, samples) -> None:
    x, y, p = (np.array(v) for v in zip(*samples))
    wx, wy = cordic.rotate(x, y, p)
    for s, g, w in zip(samples, got, zip(wx.tolist(), wy.tolist())):
        turn = (s[2] % 65536) * 360 / 65536
        assert g == w, f"({s[0]}, {s[1]}) turned by {turn:.2f} degrees gives {g}, the model says {w}"


@cocotb.test()
async def sine_and_cosine(dut):
    """Turn (19898, 0) through a full circle: the gain brings it up to 32767."""
    samples = [(19898, 0, p - 32768) for p in range(0, 65536, 101)]
    compare(await rotate(dut, samples), samples)


@cocotb.test()
async def random_rotations(dut):
    rng = random.Random(8)
    samples = [(rng.randint(-32768, 32767), rng.randint(-32768, 32767), rng.randint(-32768, 32767)) for _ in range(1500)]
    samples += [(x, y, p) for x in (-32768, 32767) for y in (-32768, 32767) for p in (-32768, -16384, -1, 0, 16383, 16384, 8192)]
    compare(await rotate(dut, samples), samples)


def test_gain_and_reach() -> None:
    assert cordic.gain() == pytest.approx(1.64676, abs=1e-5)
    assert cordic.reach_deg() == pytest.approx(99.88, abs=0.01)
    assert round(19898 * cordic.gain()) == 32767


def test_error_falls_about_6_db_per_stage() -> None:
    assert cordic.error_db(8) - cordic.error_db(12) == pytest.approx(24, abs=1.5)
    assert cordic.error_db(16) < -88


@pytest.mark.parametrize("hdl", f4lab.hdls())
def test_cordic_rot(hdl) -> None:
    f4lab.run(__file__, hdl, ["cordic_rot"], "cordic_rot", "test_cordic")
