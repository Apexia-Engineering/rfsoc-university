# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 9: preadd_mac with steady coefficients, then with a new c and d for every sample."""
from __future__ import annotations

import random

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

import f4lab

LATENCY = 4


async def play(dut, samples: list[tuple[int, int, int, int]], gaps: float, rng: random.Random):
    """Return (results, set of latencies seen), timing each result against its own sample."""
    dut.in_valid.value = 0
    for _ in range(8):
        await FallingEdge(dut.clk)
    sent, got, seen, k, clock = [], [], set(), 0, 0
    while clock < (sent[-1] + 12 if k == len(samples) else clock + 1):
        go = k < len(samples) and rng.random() >= gaps
        dut.in_valid.value = int(go)
        # when nothing is sent the inputs hold rubbish, as they do in a real stream
        dut.a.value, dut.b.value, dut.c.value, dut.d.value = samples[k] if go else (rng.randrange(1000), 7, -5, 99)
        if go:
            sent.append(clock)
            k += 1
        await FallingEdge(dut.clk)
        clock += 1
        if int(dut.out_valid.value):
            seen.add(clock - sent[len(got)] if len(got) < len(sent) else None)
            got.append(dut.y.value.to_signed())
    return got, seen


def check(what: str, samples, got, seen) -> None:
    want = [(a + b) * c + d for a, b, c, d in samples]
    wrong = [i for i, (g, w) in enumerate(zip(got, want)) if g != w]
    assert len(got) == len(want), f"{what}: {len(got)} results for {len(want)} samples"
    assert not wrong, f"{what}: {len(wrong)} of {len(want)} results are wrong, the first is number {wrong[0]}"
    assert seen == {LATENCY}, f"{what}: out_valid came {sorted(seen)} clocks after in_valid, expected {LATENCY}"


@cocotb.test()
async def steady_then_changing(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    rng = random.Random(9)
    w18 = lambda: rng.randrange(-(1 << 17), 1 << 17)  # noqa: E731
    w37 = lambda: rng.randrange(-(1 << 36), 1 << 36)  # noqa: E731
    changing = [(w18(), w18(), w18(), w37()) for _ in range(200)]
    lo = -(1 << 17)
    changing += [(lo, lo, lo, (1 << 36) - 1), (lo, lo, (1 << 17) - 1, -(1 << 36))]  # the largest results
    got, seen = await play(dut, changing, 0.0, rng)
    check("new c and d every sample", changing, got, seen)
    got, seen = await play(dut, changing[:100], 0.4, rng)
    check("with gaps in in_valid", changing[:100], got, seen)


@pytest.mark.parametrize("hdl", f4lab.hdls())
def test_preadd_mac(hdl: str) -> None:
    f4lab.run(__file__, hdl, ["preadd_mac"], "preadd_mac", "test_preadd_mac")
