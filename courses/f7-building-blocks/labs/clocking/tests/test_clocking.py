# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""rate_strobe: exactly NUM enables in every DEN clocks, evenly spread. mmcm.py: known settings."""
from __future__ import annotations

import sys
from fractions import Fraction as F
from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

import f7lab

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import mmcm  # noqa: E402


@cocotb.test()
async def rate_is_exact(dut):
    num, den = int(cocotb.top.NUM.value), int(cocotb.top.DEN.value)
    cocotb.start_soon(Clock(dut.clk, 4, unit="ns").start())
    dut.rst.value = 1
    await FallingEdge(dut.clk)
    await FallingEdge(dut.clk)
    dut.rst.value = 0
    high = []
    for n in range(20 * den):
        await FallingEdge(dut.clk)
        if int(dut.strobe.value):
            high.append(n)
    assert len(high) == 20 * num, f"{len(high)} enables in {20 * den} clocks, expected {20 * num}"
    gaps = {b - a for a, b in zip(high, high[1:])}
    assert gaps <= {den // num, -(-den // num)}, f"uneven: gaps of {sorted(gaps)} clocks for {num} in {den}"


@pytest.mark.parametrize("hdl", f7lab.languages())
@pytest.mark.parametrize(("num", "den"), [(1, 4), (2, 5), (3, 3), (48, 125)])
def test_rate_strobe(hdl, num, den):
    f7lab.run(LAB, hdl, ["rate_strobe"], "rate_strobe", "test_clocking", {"NUM": num, "DEN": den})


def test_overlay_clock():
    """The settings in the RFSoC 4x2 base overlay's Clocking Wizard: 310 MHz from 300 MHz."""
    assert mmcm.problems(F(300), F("120.125"), 30, F("3.875")) == []
    assert F(300) * F("120.125") / 30 / F("3.875") == 310


def test_solver():
    err, d, m, o = mmcm.solve(F("122.88"), F("307.2"))[0]
    assert err == 0 and F("122.88") * m / d / o == F("307.2")
    assert all(mmcm.problems(F(300), s[2], s[1], s[3]) == [] for s in mmcm.solve(F(300), F(310))[:200])


def test_no_fraction_between_1_and_2():
    """UG572: O is a whole number, or a multiple of 1/8 from 2 upwards."""
    assert any("between 1 and 2" in p for p in mmcm.problems(F(100), F(9), 1, F("1.5")))   # 900 / 1.5 = 600 MHz
    assert all(not 1 < s[3] < 2 for s in mmcm.solve(F("122.88"), F("737.28")))


def test_limits_are_caught():
    assert any("VCO" in p for p in mmcm.problems(F(100), F(5), 1, F(5)))        # 500 MHz VCO
    assert any("phase detector" in p for p in mmcm.problems(F(100), F(128), 12, F(2)))
    assert any("clock buffers" in p for p in mmcm.problems(F(100), F(14), 1, F(2), grade=1))  # 700 MHz on a -1 part
    assert mmcm.problems(F(100), F(14), 1, F(2)) == []  # and it is fine on a -2
