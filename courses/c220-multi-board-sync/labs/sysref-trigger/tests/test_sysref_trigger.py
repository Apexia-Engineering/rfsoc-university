# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""220 module 2: do two boards start on the same sample?

Both boards run at 307.2 MHz from a shared reference, with SYSREF every 40 clocks. Board B's clock
arrives 1.1 ns later than board A's, and its trigger 2.0 ns later. Each test fires the
trigger many times and compares the sample number, counted from a common SYSREF edge, at which each
board starts. Zero is the only good difference.
"""
from __future__ import annotations

import random
from pathlib import Path

import cocotb
import pytest
from cocotb.triggers import FallingEdge, First, ReadOnly, RisingEdge, Timer

import c220lab

LAB = Path(__file__).resolve().parent.parent
T = 3256            # clock period in ps: 307.2 MHz, rounded to an even number
N = 40              # clocks per SYSREF period: 307.2 / 7.68
CLK_SKEW = 1100     # ps
TRIG_SKEW = 2000    # ps


class Board:
    """Drives one board's clock and SYSREF, and notes the sample number of every start."""

    def __init__(self, dut, name: str, skew: int):
        self.clk, self.sysref = getattr(dut, f"clk_{name}"), getattr(dut, f"sysref_{name}")
        self.start, self.waited = getattr(dut, f"start_{name}"), getattr(dut, f"waited_{name}")
        self.skew, self.n, self.starts = skew, 0, []
        self.clk.value = 0
        self.sysref.value = 0
        cocotb.start_soon(self.run())
        cocotb.start_soon(self.watch())

    async def run(self):
        await Timer(T + self.skew, unit="ps")
        while True:
            self.clk.value = 1
            await Timer(T // 2, unit="ps")
            self.clk.value = 0
            self.sysref.value = 1 if (self.n + 1) % N < N // 2 else 0     # high for half a period
            await Timer(T - T // 2, unit="ps")
            self.n += 1

    async def watch(self):
        while True:
            await RisingEdge(self.clk)
            await ReadOnly()
            if self.start.value == 1:
                self.starts.append((self.n, int(self.waited.value)))


async def setup(dut) -> tuple[Board, Board]:
    dut.rst.value = 1
    dut.trig_a.value = 0
    dut.trig_b.value = 0
    a, b = Board(dut, "a", 0), Board(dut, "b", CLK_SKEW)
    for _ in range(4):
        await FallingEdge(dut.clk_b)
    dut.rst.value = 0
    return a, b


async def fire(dut, a: Board, b: Board, clocks_after_sysref: float):
    """Raise the trigger that long after a SYSREF edge. Returns (sample A - sample B, waited A, waited B)."""
    while a.n % N:
        await RisingEdge(dut.clk_a)
        await ReadOnly()
    await Timer(round(clocks_after_sysref * T), unit="ps")
    before = len(a.starts), len(b.starts)
    dut.trig_a.value = 1
    await Timer(TRIG_SKEW, unit="ps")
    dut.trig_b.value = 1
    timeout = Timer(3 * N * T, unit="ps")
    while (len(a.starts), len(b.starts)) < (before[0] + 1, before[1] + 1) or len(b.starts) == before[1]:
        if await First(timeout, FallingEdge(dut.clk_b)) is timeout:
            raise AssertionError("a board never started")
    await FallingEdge(dut.clk_b)
    dut.trig_a.value = 0
    dut.trig_b.value = 0
    for _ in range(6):
        await FallingEdge(dut.clk_b)
    (na, wa), (nb, wb) = a.starts[-1], b.starts[-1]
    return na - nb, wa, wb


@cocotb.test()
async def same_sample_for_any_safe_trigger(dut):
    """A trigger well away from a SYSREF edge must start both boards on the same sample, always."""
    a, b = await setup(dut)
    rng = random.Random(220)
    diffs = [(await fire(dut, a, b, rng.uniform(3, N - 6)))[0] for _ in range(40)]
    dut._log.info("differences seen: %s", {d: diffs.count(d) for d in sorted(set(diffs))})
    assert set(diffs) == {0}, f"boards started on different samples: {sorted(set(diffs))}"


@cocotb.test()
async def starts_on_a_sysref_edge(dut):
    """Every start comes the same number of clocks after a SYSREF edge, and waited measures the gap."""
    a, b = await setup(dut)
    for late in (5.3, 12.7, 30.1):
        diff, wa, _ = await fire(dut, a, b, late)
        assert diff == 0
        assert a.starts[-1][0] % N == 0, f"board A started {a.starts[-1][0] % N} clocks after SYSREF"
        # The synchronizer spends 2 to 3 clocks, so the wait is what is left of the 40.
        assert abs(wa - (N - late - 2.5)) < 1.5, f"waited {wa} for a trigger {late} clocks after SYSREF"


@cocotb.test()
async def near_the_edge_they_split(dut):
    """Close to a SYSREF edge the boards can part by a whole SYSREF period, and waited gives it away."""
    a, b = await setup(dut)
    results = [await fire(dut, a, b, N - 5 + k / 8) for k in range(40)]
    split = [r for r in results if r[0] != 0]
    dut._log.info("%d of %d triggers split the boards: %s", len(split), len(results), split[:3])
    assert split, "no trigger position split the boards, so this test is not looking in the right place"
    assert {abs(d) for d, _, _ in split} == {N}
    for _, wa, wb in split:
        assert min(wa, wb) <= 2 and max(wa, wb) >= N - 2, f"waited {wa} and {wb} do not show the near miss"


@pytest.mark.parametrize("lang", c220lab.LANGS)
def test_sysref_trigger(lang):
    c220lab.run(LAB, lang, ["sysref_trigger", "two_boards"], "two_boards", "test_sysref_trigger")
