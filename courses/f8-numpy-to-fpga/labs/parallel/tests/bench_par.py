# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""One testbench for every version of the filter: any number of lanes, with or without s_ready.

It checks the outputs against the frozen vectors first, and only then reports how
many clocks the work took. A fast wrong answer is not fast.
"""
from __future__ import annotations

import json
import os
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

import f8lab

LANES = int(os.environ.get("LANES", "1"))
SAMPLES = int(os.environ.get("SAMPLES", "0")) or None


def pack(samples: list[int]) -> int:
    """Put the oldest sample in the lowest bits."""
    return sum((v & 0xFFFF) << (16 * i) for i, v in enumerate(samples))


def unpack(word: int) -> list[int]:
    lanes = [(word >> (16 * i)) & 0xFFFF for i in range(LANES)]
    return [v - 0x10000 if v & 0x8000 else v for v in lanes]


def compare(got: list[int], want: list[int]) -> None:
    bad = [n for n, (g, w) in enumerate(zip(got, want)) if g != w]
    if bad:
        n = bad[0]
        per_lane = [sum(1 for b in bad if b % LANES == j) for j in range(LANES)]
        lanes = f" Differences per lane: {per_lane}." if LANES > 1 else ""
        raise AssertionError(f"{len(bad)} of {len(want)} outputs differ, first at {n}: got {got[n]}, want {want[n]}.{lanes}")
    assert len(got) == len(want), f"{len(got)} outputs for {len(want)} samples"


async def run(dut, gaps: bool) -> dict:
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    x = f8lab.read_hex(f8lab.VECTORS / "x.hex", 16)[:SAMPLES]
    want = f8lab.read_hex(f8lab.VECTORS / "y.hex", 16)[:SAMPLES]
    x, want = x[: len(x) // LANES * LANES], want[: len(want) // LANES * LANES]
    beats = [pack(x[i : i + LANES]) for i in range(0, len(x), LANES)]
    rng = random.Random(6)
    has_ready = hasattr(dut, "s_ready")

    dut.rst.value = 1
    dut.s_valid.value = 0
    dut.s_data.value = 0
    for _ in range(12):
        await FallingEdge(dut.clk)
    dut.rst.value = 0

    got: list[int] = []
    clock = first_in = first_out = last_out = 0
    sent = 0
    idle = 0
    while idle < 60 and len(got) < len(want):
        offer = sent < len(beats) and not (gaps and rng.random() < 0.3)
        dut.s_valid.value = int(offer)
        dut.s_data.value = beats[sent] if offer else rng.getrandbits(16 * LANES)
        # s_ready depends only on registers, so it is already steady here.
        taken = offer and (not has_ready or int(dut.s_ready.value) == 1)
        await FallingEdge(dut.clk)
        clock += 1
        if taken:
            first_in = first_in or clock
            sent += 1
        idle = 0 if taken else idle + 1
        if int(dut.m_valid.value):
            got += unpack(int(dut.m_data.value))
            first_out = first_out or clock
            last_out = clock
    compare(got, want)
    return {
        "samples": len(got),
        "latency": first_out - first_in + 1,               # edges from the one that takes x to the one that shows y
        "clocks_per_output": (last_out - first_out) / (len(got) // LANES - 1) / LANES,
    }


@cocotb.test()
async def bit_true_and_timed(dut):
    result = await run(dut, gaps=False)
    cocotb.log.info("%s", result)
    if os.environ.get("RESULT"):
        with open(os.environ["RESULT"], "w", encoding="utf-8") as f:
            json.dump(result, f)


@cocotb.test()
async def bit_true_with_gaps(dut):
    await run(dut, gaps=True)
