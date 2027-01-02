# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 4: cic_decim against np.convolve, and cic.py against itself."""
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
import cic  # noqa: E402

IN_W = 16
R_LOG2 = int(os.environ.get("R_LOG2", "4"))
STAGES = int(os.environ.get("STAGES", "4"))
RATE = 2**R_LOG2


async def decimate(dut, x: list[int]) -> list[int]:
    """Reset, send x one sample per clock, and collect y whenever y_valid is high."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.rst.value = 1
    dut.x.value = 0
    await FallingEdge(dut.clk)
    await FallingEdge(dut.clk)
    dut.rst.value = 0
    out = []
    for v in [*x, *[0] * (RATE * STAGES)]:  # the combs hold STAGES more outputs
        dut.x.value = int(v)
        await FallingEdge(dut.clk)
        if int(dut.y_valid.value):
            out.append(dut.y.value.to_signed())
    return out[STAGES : STAGES + len(x) // RATE]


def check(got: list[int], x: list[int], what: str) -> None:
    want = [int(v) for v in cic.reference(x, RATE, STAGES)][: len(got)]
    assert len(got) == len(want) > 0
    bad = next((i for i, (g, w) in enumerate(zip(got, want)) if g != w), None)
    assert bad is None, f"{what}: output {bad} is {got[bad]}, the model says {want[bad]}"


@cocotb.test()
async def small_signal(dut):
    """Inputs of +-3. This passes as soon as the combs are right, whatever the word length."""
    rng = random.Random(4)
    x = [rng.randint(-3, 3) for _ in range(40 * RATE)]
    check(await decimate(dut, x), x, "small signal")


@cocotb.test()
async def full_scale_steady(dut):
    """Full-scale DC. The integrators overflow many times over; the output must not notice."""
    x = [-32768] * (40 * RATE)
    got = await decimate(dut, x)
    check(got, x, "full-scale DC")
    assert got[-1] == -32768 * RATE**STAGES


@cocotb.test()
async def full_scale_random(dut):
    rng = random.Random(5)
    x = [rng.randint(-32768, 32767) for _ in range(60 * RATE)]
    check(await decimate(dut, x), x, "full-scale noise")


def test_model_wraps_and_still_agrees() -> None:
    x = np.full(4000, 32767)
    y, last = cic.hardware(x, 16, 16, 4)
    assert np.sum(np.abs(np.diff(last)) > 2**31) > 5, "the last integrator should have wrapped"
    ref = cic.reference(x, 16, 4)
    assert list(y) == list(ref)


def test_numbers_in_the_lesson() -> None:
    assert cic.width(16, 16, 4) == 32
    assert cic.width(16, 10, 5) == 33
    assert float(cic.response_db(0.25, 16, 4)) == pytest.approx(-3.63, abs=0.02)
    assert float(cic.response_db(0.75, 16, 4)) == pytest.approx(-41.7, abs=0.1)
    assert cic.corrected_ripple_db(16, 4, 0.25) < 0.1
    # Decimate by 10 with 5 stages: 10**5 fills 17 bits to 76%, so the top bits read 2.35 dB low.
    assert 20 * np.log10(cic.gain(10, 5) / 2**17) == pytest.approx(-2.35, abs=0.01)


@pytest.mark.parametrize("hdl", f4lab.hdls())
@pytest.mark.parametrize("r_log2,stages", [(4, 4), (3, 3)])
def test_cic_decim(hdl, r_log2, stages) -> None:
    f4lab.run(__file__, hdl, ["cic_decim"], "cic_decim", "test_cic", parameters={"R_LOG2": r_log2, "N": stages},
              tag=f"r{r_log2}n{stages}", extra_env={"R_LOG2": str(r_log2), "STAGES": str(stages)})
