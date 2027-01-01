# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 8: fir_sym against the same frozen vectors the model must match."""
from __future__ import annotations

import sys
from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

import f4lab

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import design_fir as d  # noqa: E402

LATENCY = 4


@cocotb.test()
async def matches_frozen_vectors(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    x = d.from_hex(d.VECTORS / "stim.mem", d.X_W).tolist()
    want = d.from_hex(d.VECTORS / "expected.mem", d.Y_W).tolist()
    dut.rst.value = 1
    dut.in_valid.value = 0
    for _ in range(4):
        await FallingEdge(dut.clk)
    dut.rst.value = 0
    got = []
    for clock in range(len(x) + LATENCY):
        dut.in_valid.value = int(clock < len(x))
        if clock < len(x):
            dut.x.value = x[clock]
        await FallingEdge(dut.clk)
        if int(dut.out_valid.value):
            assert clock + 1 - len(got) == LATENCY, f"output {len(got)} came after {clock + 1 - len(got)} clocks"
            got.append(dut.y.value.to_signed())
            assert got[-1] == want[len(got) - 1], f"output {len(got) - 1}: got {got[-1]}, expected {want[len(got) - 1]}"
    assert len(got) == len(want)


@pytest.mark.parametrize("hdl", f4lab.hdls())
def test_rtl(hdl: str) -> None:
    f4lab.run(__file__, hdl, ["fir_sym"], "fir_sym", "test_rtl")
