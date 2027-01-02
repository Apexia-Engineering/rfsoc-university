# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""delay_line against a Python list, with a reset in the middle of the stream."""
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
import lut_cost  # noqa: E402


@cocotb.test()
async def comes_out_delay_clocks_later(dut):
    delay, width = int(cocotb.top.DELAY.value), len(dut.d)
    rng = random.Random(5)
    cocotb.start_soon(Clock(dut.clk, 4, unit="ns").start())
    dut.rst.value, dut.in_valid.value, dut.d.value = 1, 0, 0
    for _ in range(delay + 2):
        await FallingEdge(dut.clk)
    model = [None] * delay  # oldest first; None where nothing valid is travelling
    for n in range(12 * delay + 60):
        rst = int(n == 6 * delay + 7)
        valid, d = rng.randrange(2), rng.randrange(1 << width)
        dut.rst.value, dut.in_valid.value, dut.d.value = rst, valid, d
        model = [None] * delay if rst else model[1:] + [d if valid else None]
        await FallingEdge(dut.clk)
        want = model[0]
        assert str(dut.out_valid.value) in "01", f"clock {n}: out_valid is {dut.out_valid.value}; was it ever reset?"
        assert int(dut.out_valid.value) == (want is not None), f"clock {n}: out_valid is wrong for a delay of {delay}"
        if want is not None:
            assert int(dut.q.value) == want, f"clock {n}: q = {dut.q.value}, expected {want:#x}"


@pytest.mark.parametrize("hdl", f7lab.languages())
@pytest.mark.parametrize("delay", [2, 20])
def test_delay_line(hdl, delay):
    f7lab.run(LAB, hdl, ["delay_line"], "delay_line", "test_delay_line", {"WIDTH": 16, "DELAY": delay})


@pytest.mark.skipif(f7lab.yosys_command() is None, reason="needs Yosys: pip install yowasp-yosys")
def test_data_is_in_srls():
    """20 x 32 bits of data must sit in LUTs, not in 640 flip-flops."""
    r = f7lab.resources(LAB, "sv" if "sv" in f7lab.languages() else "vhdl", ["delay_line"], "delay_line",
                        {"WIDTH": 32, "DELAY": 20})
    assert 32 <= r["srl"] <= 64 and r["ff"] <= 60, f"expected about 32 shift-register LUTs, got {r}"


def test_cost_by_hand():
    assert lut_cost.srl_luts(32, 20) == 32
    assert lut_cost.srl_luts(32, 33) == 32      # 32 places in the SRL and one in the flip-flop
    assert lut_cost.srl_luts(32, 34) == 64
    assert lut_cost.lutram_luts(14, 32) == 8
    assert lut_cost.lutram_luts(36, 64) == 44
    assert lut_cost.lutram_luts(6, 32) == 4
