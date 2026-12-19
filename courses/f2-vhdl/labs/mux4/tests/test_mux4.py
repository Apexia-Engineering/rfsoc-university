# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F2 module 4: the same exhaustive test on all three multiplexers."""
from __future__ import annotations

from pathlib import Path

import cocotb
import pytest
from cocotb.triggers import Timer

import f2lab

LAB = Path(__file__).resolve().parent.parent


@cocotb.test()
async def selects_every_input(dut):
    """All 16 data words times all 4 selects: y = d(sel)."""
    for d in range(16):
        for sel in range(4):
            dut.d.value, dut.sel.value = d, sel
            await Timer(1, unit="ns")
            expected = (d >> sel) & 1
            assert int(dut.y.value) == expected, f"d={d:04b} sel={sel}: y={dut.y.value}, expected d({sel})={expected}"


@pytest.mark.parametrize("top", ["mux4_select", "mux4_when", "mux4_gates"])
def test_mux4(top: str) -> None:
    f2lab.run(LAB, [f"{top}.vhd"], top, "test_mux4")
