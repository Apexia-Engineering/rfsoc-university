# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 3: every structure must give exactly what np.convolve gives, at its own latency."""
from __future__ import annotations

import os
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
import coeffs  # noqa: E402

H = coeffs.design()[1]
N = len(H)
# Clocks from the edge that takes a sample to the edge that puts H[0] times it on y.
# Your design comes first, so that a failure shows up at once.
LATENCY = {"fir_symmetric": N // 2 + 4, "fir_direct": 3, "fir_transposed": 3, "fir_systolic": N + 3}
ARCH = os.environ.get("ARCH", "fir_direct")


async def filter_through(dut, x: list[int]) -> list[int]:
    """Send x, one sample per clock, with zeros around it; return the full convolution."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    lat = LATENCY[ARCH]
    dut.x.value = 0
    for _ in range(3 * N):
        await FallingEdge(dut.clk)
    out = []
    for v in [*x, *[0] * (N - 1 + lat)]:
        dut.x.value = int(v)
        await FallingEdge(dut.clk)
        out.append(dut.y.value.to_signed())
    return out[lat - 1 : lat - 1 + len(x) + N - 1]


@cocotb.test()
async def impulse_response_is_the_coefficients(dut):
    """A single 1 must read the coefficients back, in order. This is the first test for any FIR."""
    got = await filter_through(dut, [1])
    assert got == [int(v) for v in H], f"impulse response {got}\nexpected         {[int(v) for v in H]}"


@cocotb.test()
async def full_scale(dut):
    """The input that makes the largest output this filter can produce, and its negative."""
    worst = [32767 if h > 0 else -32768 for h in H[::-1]]
    for sign in (1, -1):
        x = [max(-32768, min(32767, sign * v)) for v in worst]
        got = await filter_through(dut, x)
        assert got == [int(v) for v in np.convolve(x, H)], "full-scale input: is some node too narrow?"


@cocotb.test()
async def random_samples(dut):
    """800 random samples at every level from quiet to full scale."""
    rng = random.Random(3)
    x = [rng.randint(-(1 << s), (1 << s) - 1) for s in (3, 8, 12, 15) for _ in range(200)]
    got = await filter_through(dut, x)
    want = [int(v) for v in np.convolve(x, H)]
    bad = next((i for i, (g, w) in enumerate(zip(got, want)) if g != w), None)
    assert bad is None, f"output {bad} is {got[bad]}, np.convolve says {want[bad]}"


def test_coefficients_meet_the_spec() -> None:
    assert list(H) == list(H[::-1]), "the filter must be symmetric"
    assert coeffs.stopband_db(H) < -45
    assert coeffs.out_width(H) == 32


@pytest.mark.parametrize("hdl", f4lab.hdls())
@pytest.mark.parametrize("arch", list(LATENCY))
def test_fir(hdl, arch) -> None:
    f4lab.run(__file__, hdl, ["fir_pkg", arch], arch, "test_fir", extra_env={"ARCH": arch})
