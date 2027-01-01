# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F1 module 11: burst_stats against a Python model that unpacks the same structs."""
from __future__ import annotations

from pathlib import Path

import cocotb
import numpy as np

import f1lab
from f1lab import start, tick, uint

LAB = Path(__file__).resolve().parent.parent
PKG = "capture_pkg.sv"


def pack(fields: list[tuple[int, int]]) -> int:
    """A packed struct as a number: (value, width) pairs, first field at the top."""
    word = 0
    for value, width in fields:
        word = (word << width) | (int(value) & ((1 << width) - 1))
    return word


def unpack(word: int, widths: list[int]) -> list[int]:
    out = []
    for width in reversed(widths):  # the last field is at bit 0
        out.append(word & ((1 << width) - 1))
        word >>= width
    return out[::-1]


def beat(last: int, over: int, channel: int, sample: int) -> int:
    return pack([(last, 1), (over, 1), (channel, 2), (sample, 16)])


async def run_burst(dut, rng, channel: int, samples: np.ndarray, over: np.ndarray, gaps: bool = True) -> None:
    """Send one burst and check the one report that it must produce."""
    for i, s in enumerate(samples):
        while gaps and rng.random() < 0.3:  # junk on the bus while in_valid is low
            await tick(dut, in_valid=0, in_beat=int(rng.integers(0, 1 << 20)))
            assert uint(dut.out_valid) == 0, "out_valid is high with no last beat before it"
        last = int(i == len(samples) - 1)
        await tick(dut, in_valid=1, in_beat=beat(last, over[i], channel, s))
        assert uint(dut.out_valid) == last, f"beat {i + 1} of {len(samples)}: out_valid is {uint(dut.out_valid)}, last was {last}"
    got = dict(zip(("channel", "overrange", "count", "peak"), unpack(uint(dut.out_stats), [2, 1, 10, 16])))
    want = {"channel": channel, "overrange": int(over.any()), "count": len(samples), "peak": int(np.abs(samples).max())}
    assert got == want, f"a burst of {len(samples)} on channel {channel}: expected {want}, got {got}"


@cocotb.test()
async def one_short_burst(dut):
    rng = np.random.default_rng(1)
    await start(dut, in_valid=0, in_beat=0)
    await run_burst(dut, rng, 2, np.array([120, -300, 7]), np.zeros(3, int), gaps=False)
    await tick(dut, in_valid=0)
    assert uint(dut.out_valid) == 0, "out_valid must be high for one clock only"


@cocotb.test()
async def corners(dut):
    """One sample; the most negative sample; an overrange that must not leak; the longest burst."""
    rng = np.random.default_rng(2)
    await start(dut, in_valid=0, in_beat=0)
    await run_burst(dut, rng, 0, np.array([-32768]), np.array([1]), gaps=False)
    await run_burst(dut, rng, 1, np.array([5]), np.array([0]), gaps=False)
    await run_burst(dut, rng, 3, np.full(1023, 1), np.zeros(1023, int), gaps=False)
    await run_burst(dut, rng, 2, np.array([0, 0]), np.zeros(2, int), gaps=False)


@cocotb.test()
async def reset_forgets_a_burst(dut):
    rng = np.random.default_rng(3)
    await start(dut, in_valid=0, in_beat=0)
    for s in (30000, 30001):
        await tick(dut, in_valid=1, in_beat=beat(0, 1, 1, s))
    await tick(dut, rst=1, in_valid=0)
    dut.rst.value = 0
    await run_burst(dut, rng, 0, np.array([4, 5]), np.zeros(2, int))


@cocotb.test()
async def random_bursts(dut):
    rng = np.random.default_rng(4)
    await start(dut, in_valid=0, in_beat=0)
    for _ in range(150):
        n = int(rng.integers(1, 30))
        samples = rng.integers(-32768, 32768, n) >> int(rng.integers(0, 15))
        await run_burst(dut, rng, int(rng.integers(0, 4)), samples, (rng.random(n) < 0.05).astype(int))


def test_burst_stats() -> None:
    f1lab.run(LAB, [PKG, "burst_stats.sv"], "burst_stats", "test_burst_stats")


def test_through_an_interface() -> None:
    """The same core behind an interface port, on Verilator."""
    printed = f1lab.sim(
        LAB,
        [PKG, "burst_stats.sv", "../sv-types/iface/beat_if.sv", "../sv-types/iface/burst_stats_if.sv", "../sv-types/iface/tb_iface.sv"],
        "tb_iface",
        tools=("verilator",),
    )
    assert "RX_C: 3 samples, peak 32768" in printed["verilator"]
