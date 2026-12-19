# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F2 module 2: every data word, with the right and the wrong parity bit."""
from __future__ import annotations

from pathlib import Path

import cocotb
from cocotb.triggers import Timer

import f2lab

LAB = Path(__file__).resolve().parent.parent


@cocotb.test()
async def flags_wrong_parity(dut):
    """error_out is high exactly when parity_in is not the even parity of data."""
    for data in range(16):
        even = bin(data).count("1") % 2  # the bit that makes the ones count even
        for parity_in in (0, 1):
            dut.data.value = data
            dut.parity_in.value = parity_in
            await Timer(1, unit="ns")
            expected = 1 if parity_in != even else 0
            assert int(dut.error_out.value) == expected, (
                f"data={data:04b} parity_in={parity_in}: error_out={dut.error_out.value}, expected {expected}"
            )


def test_parity_check() -> None:
    f2lab.run(LAB, ["parity_check.vhd"], "parity_check", "test_parity_check")
