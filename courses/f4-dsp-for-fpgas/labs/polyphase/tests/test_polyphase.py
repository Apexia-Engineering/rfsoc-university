# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 4: pfir_decim against filter-then-drop in NumPy."""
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
import polyphase as pp  # noqa: E402

H = pp.design()


async def decimate(dut, x: list[int]) -> list[int]:
    """Clear the delay line, reset, then send x one sample per clock and collect the outputs."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.rst.value = 1
    dut.x.value = 0
    for _ in range(pp.TAPS + 8):
        await FallingEdge(dut.clk)
    dut.rst.value = 0
    out = []
    for v in [*x, *[0] * 8]:
        dut.x.value = int(v)
        await FallingEdge(dut.clk)
        if int(dut.y_valid.value):
            out.append(dut.y.value.to_signed())
    return out[: len(x) // pp.M]


def compare(got: list[int], x: list[int], what: str) -> None:
    want = [int(v) for v in pp.filter_then_drop(np.array(x), H)]
    bad = next((i for i, (g, w) in enumerate(zip(got, want)) if g != w), None)
    assert len(got) == len(want) and bad is None, (
        f"{what}: output {bad} is {got[bad] if bad is not None else len(got)}, NumPy says {want[bad] if bad is not None else len(want)}"
    )


@cocotb.test()
async def dc_gain(dut):
    """Full-scale DC, once the filter has filled. This cannot tell one coefficient order from another."""
    got = await decimate(dut, [32767] * 160)
    assert got[-1] == 32767 * int(H.sum())


@cocotb.test()
async def impulses(dut):
    """One impulse at each position in a block: together they read back every coefficient."""
    for start in range(pp.M):
        x = [0] * (pp.TAPS + 2 * pp.M)
        x[start] = 1
        compare(await decimate(dut, x), x, f"impulse at sample {start}")


@cocotb.test()
async def random_samples(dut):
    rng = random.Random(7)
    x = [rng.randint(-32768, 32767) for _ in range(1200)]
    compare(await decimate(dut, x), x, "random samples")


def test_polyphase_is_the_same_filter() -> None:
    x = np.random.default_rng(1).integers(-32768, 32768, 2000)
    assert np.array_equal(pp.polyphase(x, H), pp.filter_then_drop(x, H))
    assert pp.level_db(H, 0.15, 0.5)[1] < -60


@pytest.mark.parametrize("hdl", f4lab.hdls())
def test_pfir_decim(hdl) -> None:
    f4lab.run(__file__, hdl, ["pfir_pkg", "pfir_decim"], "pfir_decim", "test_polyphase")
