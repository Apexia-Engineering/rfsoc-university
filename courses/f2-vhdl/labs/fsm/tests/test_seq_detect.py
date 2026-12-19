# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F2 module 9: seq_detect against a Python model on fixed and random bit streams."""
from __future__ import annotations

import random
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge

import f2lab

LAB = Path(__file__).resolve().parent.parent


def expected_found(bits: list[int]) -> list[int]:
    """found in cycle k is 1 when bits k-4 .. k-1 were 1, 0, 1, 1."""
    return [1 if k >= 4 and bits[k - 4 : k] == [1, 0, 1, 1] else 0 for k in range(len(bits) + 1)]


async def run_stream(dut, bits: list[int]) -> None:
    """Reset, then drive one bit per clock. Inputs change on the falling edge,
    outputs are read just after the rising edge that samples each bit."""
    await FallingEdge(dut.clk)
    dut.rst.value = 1
    dut.din.value = 0
    await FallingEdge(dut.clk)
    dut.rst.value = 0
    want = expected_found(bits)
    for k, bit in enumerate(bits):
        dut.din.value = bit
        await RisingEdge(dut.clk)
        await ReadOnly()
        got = int(dut.found.value)
        recent = "".join(map(str, bits[max(0, k - 5) : k + 1]))
        assert got == want[k + 1], f"after ...{recent} (bit {k}): found={got}, expected {want[k + 1]}"
        await FallingEdge(dut.clk)


@cocotb.test()
async def finds_overlapping_matches(dut):
    """Hand-picked streams: overlaps, near misses and back-to-back matches."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    for stream in ["1011", "1011011", "10111011", "1101011", "10101011", "100101100", "1011101101011"]:
        await run_stream(dut, [int(c) for c in stream])


@cocotb.test()
async def random_stream(dut):
    """2,000 random bits."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    rng = random.Random(9)
    await run_stream(dut, [rng.randrange(2) for _ in range(2000)])


def test_seq_detect() -> None:
    f2lab.run(LAB, ["seq_detect.vhd"], "seq_detect", "test_seq_detect")
