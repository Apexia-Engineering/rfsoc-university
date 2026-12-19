# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F2 module 10: adder4 on all 512 inputs (a, b and carry in)."""
from __future__ import annotations

from pathlib import Path

import cocotb
from cocotb.triggers import Timer

import f2lab

LAB = Path(__file__).resolve().parent.parent


@cocotb.test()
async def adds_everything(dut):
    """sum and cout together equal a + b + cin."""
    for a in range(16):
        for b in range(16):
            for cin in (0, 1):
                dut.a.value, dut.b.value, dut.cin.value = a, b, cin
                await Timer(1, unit="ns")
                got = int(dut.cout.value) * 16 + int(dut.sum.value)
                assert got == a + b + cin, f"{a} + {b} + {cin}: cout,sum = {got}"


def test_adder4() -> None:
    f2lab.run(LAB, ["full_adder.vhd", "adder4.vhd"], "adder4", "test_adder4")
