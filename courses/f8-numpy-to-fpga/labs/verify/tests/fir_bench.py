# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The cocotb half of the lab: drive fir_pipe, collect what comes out, compare.

The stimulus, the gaps and the comparison come from bench.py in work/ or solution/.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

import f8lab

LAB = Path(__file__).resolve().parent.parent
bench = f8lab.load(LAB / f8lab.which() / "bench.py", "bench_under_test")


def selected() -> tuple[list[int], list[int]]:
    """Input samples and golden outputs for the chosen parts of the frozen vectors."""
    x = f8lab.read_hex(f8lab.VECTORS / "x.hex", 16)
    y = f8lab.read_hex(f8lab.VECTORS / "y.hex", 16)
    parts = json.loads((f8lab.VECTORS / "manifest.json").read_text(encoding="utf-8"))["parts"]
    xs: list[int] = []
    ys: list[int] = []
    for p in parts:
        if p["name"] in bench.PARTS:                      # each part ends in 31 zeros, so parts are independent
            xs += x[p["start"] : p["start"] + p["samples"]]
            ys += y[p["start"] : p["start"] + p["samples"]]
    return xs, ys


@cocotb.test()
async def matches_golden(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    rng = random.Random(5)
    x, want = selected()
    dut.rst.value = 1
    dut.s_valid.value = 0
    dut.s_data.value = 0
    for _ in range(12):                                   # long enough to flush every register
        await FallingEdge(dut.clk)
    dut.rst.value = 0

    got: list[int] = []
    for beat in bench.beats(x, rng) + [None] * 12:        # the last 12 clocks let the pipeline drain
        # Inputs change on the falling edge; the outputs there have been steady for half a clock.
        dut.s_valid.value = int(beat is not None)
        dut.s_data.value = rng.randrange(-32768, 32768) if beat is None else beat  # junk while valid is low
        await FallingEdge(dut.clk)
        if int(dut.m_valid.value):
            got.append(dut.m_data.value.to_signed())
    cocotb.log.info("sent %d samples, compared %d outputs", len(x), len(got))
    bench.check(got, want)
