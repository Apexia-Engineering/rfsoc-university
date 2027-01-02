# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""mac against Python integers: sums back to back, with gaps, and at full scale."""
from __future__ import annotations

import random
import sys
from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

import f7lab

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import dsp_count  # noqa: E402
import power_meter  # noqa: E402



@cocotb.test()
async def sums_match(dut):
    rng = random.Random(9)
    A_MIN, B_MIN = -(1 << (len(dut.a) - 1)), -(1 << (len(dut.b) - 1))
    sums = [[(3, 5)], [(1, 1), (1, 1), (1, 1)], [(A_MIN, B_MIN)] * 8, [(-A_MIN - 1, B_MIN)] * 8]
    for _ in range(40):
        sums.append([(rng.randrange(A_MIN, -A_MIN), rng.randrange(B_MIN, -B_MIN)) for _ in range(rng.randrange(1, 9))])
    want = [sum(a * b for a, b in s) for s in sums]
    wide = lambda x: ((x + (1 << 47)) % (1 << 48)) - (1 << 47)  # what 48 bits can hold
    want = [wide(x) for x in want]
    beats = [(a, b, i == 0, i == len(s) - 1) for s in sums for i, (a, b) in enumerate(s)]
    cocotb.start_soon(Clock(dut.clk, 4, unit="ns").start())
    dut.in_valid.value, dut.first.value, dut.last.value, dut.a.value, dut.b.value = 0, 0, 0, 0, 0
    for _ in range(4):
        await FallingEdge(dut.clk)
    got, idle = [], 0
    while idle < 6:
        go = bool(beats) and rng.randrange(4) != 0
        a, b, first, last = beats.pop(0) if go else (rng.randrange(100), rng.randrange(100), rng.randrange(2), rng.randrange(2))
        dut.in_valid.value, dut.first.value, dut.last.value = int(go), int(first), int(last)
        dut.a.value, dut.b.value = a & (2 ** len(dut.a) - 1), b & (2 ** len(dut.b) - 1)
        idle = idle if beats or go else idle + 1
        await FallingEdge(dut.clk)
        if str(dut.out_valid.value) == "1":
            k = len(got)
            got.append(dut.p.value.to_signed())
            assert k < len(want), "more sums came out than went in"
            assert got[k] == want[k], f"sum {k} of {len(sums[k])} products: p = {got[k]}, expected {want[k]}"
    assert len(got) == len(want), f"{len(want)} sums went in and {len(got)} came out"


@pytest.mark.parametrize("hdl", f7lab.languages())
def test_mac(hdl):
    f7lab.run(LAB, hdl, ["mac"], "mac", "test_mac")


@pytest.mark.skipif(f7lab.yosys_command() is None, reason="needs Yosys: pip install yowasp-yosys")
def test_it_is_one_dsp():
    """All three pipeline stages and the accumulator must fit in one slice.

    Yosys packs registers into the 7-series DSP48E1 only, so this checks the coding style there, at
    25 x 18, the DSP48E1's size. Vivado does the same packing for the DSP48E2.
    """
    r = f7lab.resources(LAB, "sv" if "sv" in f7lab.languages() else "vhdl", ["mac"], "mac", {"A_W": 25}, family="xc7")
    assert r["dsp"] == 1 and r["ff"] <= 8, f"expected one DSP slice and a few control flip-flops, got {r}"


def test_count_by_hand():
    assert [dsp_count.dsps(*x) for x in ((16, 16), (27, 18), (18, 27), (28, 18), (27, 19), (32, 32))] == [1, 1, 1, 2, 2, 4]
    assert dsp_count.guard_terms(27, 18) == 15
    assert dsp_count.guard_terms(16, 16) == 131071


def test_power_meter_wraps():
    """Right while the tone is weak, negative when it is strong."""
    assert power_meter.power_sum(41_000)[0] == power_meter.power_sum(41_000)[1]
    shown, true = power_meter.power_sum(80_000)
    assert shown < 0 < true
