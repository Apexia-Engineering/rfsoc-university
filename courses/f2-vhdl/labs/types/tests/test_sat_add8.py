# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F2 module 8: sat_add8 on every one of the 65,536 input pairs."""
from __future__ import annotations

from pathlib import Path

import cocotb
from cocotb.triggers import Timer

import f2lab

LAB = Path(__file__).resolve().parent.parent


def s8(x: int) -> int:
    return x - 256 if x & 0x80 else x


@cocotb.test()
async def clamps_every_pair(dut):
    """y = clamp(a + b, -128, 127) and sat says when clamping happened."""
    for a in range(256):
        for b in range(256):
            dut.a.value, dut.b.value = a, b
            await Timer(1, unit="ns")
            total = s8(a) + s8(b)
            want = max(-128, min(127, total))
            got = s8(int(dut.y.value))
            assert got == want, f"{s8(a)} + {s8(b)}: y={got}, expected {want}"
            assert int(dut.sat.value) == (want != total), f"{s8(a)} + {s8(b)}: sat={dut.sat.value}"


def test_sat_add8() -> None:
    f2lab.run(LAB, ["sat_add8.vhd"], "sat_add8", "test_sat_add8")
