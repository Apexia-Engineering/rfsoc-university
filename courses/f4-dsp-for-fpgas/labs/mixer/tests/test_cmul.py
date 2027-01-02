# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 7: cmul4 and cmul3 against the same Python product, corners first."""
from __future__ import annotations

import itertools
import os
import random

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge

import f4lab

A_W, B_W = 16, 18
LATENCY = int(os.environ.get("F4_LATENCY", "0"))


def product(ai: int, aq: int, bi: int, bq: int) -> tuple[int, int]:
    return ai * bi - aq * bq, ai * bq + aq * bi


def stimulus() -> list[tuple[int, int, int, int]]:
    """Every corner of both ranges, then random values."""
    ca = [-(1 << (A_W - 1)), -1, 0, 1, (1 << (A_W - 1)) - 1]
    cb = [-(1 << (B_W - 1)), -1, 0, 1, (1 << (B_W - 1)) - 1]
    rng = random.Random(7)
    ra = lambda: rng.randrange(-(1 << (A_W - 1)), 1 << (A_W - 1))  # noqa: E731
    rb = lambda: rng.randrange(-(1 << (B_W - 1)), 1 << (B_W - 1))  # noqa: E731
    return list(itertools.product(ca, ca, cb, cb)) + [(ra(), ra(), rb(), rb()) for _ in range(300)]


@cocotb.test()
async def matches_python(dut):
    """Full precision, every corner, with gaps in in_valid."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    rng = random.Random(70)
    dut.in_valid.value = 0
    for _ in range(8):
        await FallingEdge(dut.clk)
    sent, got = [], []
    queue = stimulus()
    clock, first_in, first_out = 0, None, None
    while len(got) < len(stimulus()) and clock < 10 * len(stimulus()):
        if queue and rng.random() < 0.8:
            x = queue.pop(0)
            sent.append(x)
            dut.ai.value, dut.aq.value, dut.bi.value, dut.bq.value = x
            dut.in_valid.value = 1
            first_in = clock if first_in is None else first_in
        else:
            dut.in_valid.value = 0
        await RisingEdge(dut.clk)
        await ReadOnly()
        clock += 1
        if int(dut.out_valid.value):
            first_out = clock if first_out is None else first_out
            i = len(got)
            got.append((dut.pi.value.to_signed(), dut.pq.value.to_signed()))
            assert got[-1] == product(*sent[i]), f"input {i} {sent[i]}: got {got[-1]}, want {product(*sent[i])}"
        await FallingEdge(dut.clk)
    assert len(got) == len(stimulus()), f"{len(got)} results for {len(stimulus())} inputs"
    assert first_out - first_in == LATENCY, f"latency {first_out - first_in}, expected {LATENCY}"


@pytest.mark.parametrize("hdl", f4lab.hdls())
@pytest.mark.parametrize("top,latency", [("cmul4", 3), ("cmul3", 4)])
def test_cmul(hdl: str, top: str, latency: int) -> None:
    f4lab.run(__file__, hdl, [top], top, "test_cmul", extra_env={"F4_LATENCY": str(latency)})
