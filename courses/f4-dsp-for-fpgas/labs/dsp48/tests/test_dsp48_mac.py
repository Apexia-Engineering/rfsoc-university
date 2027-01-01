# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 2: dsp48_mac against the clock-by-clock model, and at its limits."""
from __future__ import annotations

import os
import random
import sys
from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

import f4lab

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dsp48_model import Dsp48Mac, dot  # noqa: E402

RND = int(os.environ.get("RND", "0"))
A_MAX, A_MIN = 2**26 - 1, -(2**26)
B_MAX, B_MIN = 2**17 - 1, -(2**17)


async def start(dut) -> None:
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    for name in ("a", "d", "b", "first", "last"):
        getattr(dut, name).value = 0
    for _ in range(6):
        await FallingEdge(dut.clk)


async def sums(dut, blocks: list[list[tuple[int, int, int]]]) -> list[int]:
    """Send blocks of (a, d, b) back to back; collect p whenever done is high."""
    out = []
    beats = [(x, i == 0, i == len(blk) - 1) for blk in blocks for i, x in enumerate(blk)]
    for (a, d, b), first, last in [*beats, *[((0, 0, 0), False, False)] * 6]:
        dut.a.value, dut.d.value, dut.b.value = a, d, b
        dut.first.value, dut.last.value = int(first), int(last)
        await FallingEdge(dut.clk)
        if int(dut.done.value):
            out.append(dut.p.value.to_signed())
    return out


@cocotb.test()
async def one_product(dut):
    """One product with zeros on both sides: (3 + 4) * 5. Wrong if b is early or late."""
    await start(dut)
    got = await sums(dut, [[(3, 4, 5)]])
    assert got == [RND + 35], f"(3 + 4) * 5 gave {got}, expected [{RND + 35}]: does b reach the multiplier with a + d?"


@cocotb.test()
async def back_to_back_sums(dut):
    """Two sums with no gap. Wrong if first clears the accumulator one product early or late."""
    await start(dut)
    blocks = [[(1, 0, 10), (2, 0, 10), (3, 0, 10)], [(4, 0, 10), (5, 0, 10)]]
    got = await sums(dut, blocks)
    want = [RND + 60, RND + 90]
    assert got == want, f"10+20+30 and 40+50 gave {got}, expected {want}: does first reach p with its own product?"


@cocotb.test()
async def every_clock_matches_the_model(dut):
    """2,000 random clocks, comparing p and done on every one of them after the first sum starts."""
    await start(dut)
    rng = random.Random(2)
    model = Dsp48Mac(rnd=RND)
    started = -1
    for k in range(2000):
        first = int(rng.random() < 0.1)
        last = int(rng.random() < 0.1)
        a, d, b = rng.randint(A_MIN, A_MAX), rng.randint(A_MIN, A_MAX), rng.randint(B_MIN, B_MAX)
        dut.a.value, dut.d.value, dut.b.value = a, d, b
        dut.first.value, dut.last.value = first, last
        await FallingEdge(dut.clk)
        p, done = model.step(a, d, b, first, last)
        if first and started < 0:
            started = k + 3
        if started >= 0 and k >= started:
            assert (dut.p.value.to_signed(), int(dut.done.value)) == (p, done), f"clock {k}"


@cocotb.test()
async def the_limits(dut):
    """Fifteen worst-case products fit in 48 bits; the sixteenth wraps. The pre-adder wraps at 27 bits."""
    await start(dut)
    worst = (A_MIN, 0, B_MIN)  # +2**43, the largest product there is
    fits, wraps, pre = await sums(dut, [[worst] * 15, [worst] * 16, [(A_MAX, A_MAX, 1)]])
    assert fits == dot([A_MIN] * 15, [0] * 15, [B_MIN] * 15, RND) == RND + 15 * 2**43
    assert wraps == RND - 2**47, "sixteen products of 2**43 are 2**47, one more than P can hold"
    assert pre == RND - 2, "2**26 - 1 twice is 2**27 - 2, which reads as -2 in 27 bits"


@pytest.mark.parametrize("hdl", f4lab.hdls())
@pytest.mark.parametrize("rnd", [0, 16384])
def test_dsp48_mac(hdl, rnd) -> None:
    f4lab.run(__file__, hdl, ["dsp48_mac"], "dsp48_mac", "test_dsp48_mac", parameters={"RND": rnd},
              tag=f"rnd{rnd}", extra_env={"RND": str(rnd)})
