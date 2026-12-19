# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F2 module 5: prio_enc8 on all 256 request words, seg7 on all 16 digits."""
from __future__ import annotations

from pathlib import Path

import cocotb
from cocotb.triggers import Timer

import f2lab

LAB = Path(__file__).resolve().parent.parent

# Segments lit for each hex digit, as "gfedcba" bit patterns.
SEG = [0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07, 0x7F, 0x6F, 0x77, 0x7C, 0x39, 0x5E, 0x79, 0x71]


@cocotb.test()
async def highest_request_wins(dut):
    """idx names the highest set bit; valid is 0 only for req = 0."""
    for req in range(256):
        dut.req.value = req
        await Timer(1, unit="ns")
        if req == 0:
            assert int(dut.valid.value) == 0, "req=00000000: valid should be 0"
            continue
        expected = req.bit_length() - 1
        assert int(dut.valid.value) == 1, f"req={req:08b}: valid should be 1"
        assert int(dut.idx.value) == expected, f"req={req:08b}: idx={int(dut.idx.value)}, expected {expected}"


@cocotb.test()
async def every_hex_digit(dut):
    """seg lights the standard pattern for 0 to F."""
    for digit in range(16):
        dut.digit.value = digit
        await Timer(1, unit="ns")
        assert int(dut.seg.value) == SEG[digit], f"digit {digit:X}: seg={dut.seg.value}"


def test_prio_enc8() -> None:
    f2lab.run(LAB, ["prio_enc8.vhd"], "prio_enc8", "test_processes", tag="prio_enc8", testcase="highest_request_wins")


def test_seg7() -> None:
    f2lab.run(LAB, ["seg7.vhd"], "seg7", "test_processes", tag="seg7", testcase="every_hex_digit")
