# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F3 module 2: check round_gain against a golden model, bit for bit (reference answer)."""
import cocotb
import numpy as np
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, RisingEdge

from model import exact, model


async def run(dut, x, g, gap_every=0):
    """Send one sample per clock, collect the valid outputs, and return them as an array."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.in_valid.value = 0
    dut.rst.value = 1
    await ClockCycles(dut.clk, 3)
    dut.rst.value = 0
    got = []

    async def collect():
        while True:
            await RisingEdge(dut.clk)
            if dut.out_valid.value == 1:
                assert dut.out_data.value.is_resolvable, f"output {len(got)}: out_valid is 1 but out_data is {dut.out_data.value}"
                got.append(dut.out_data.value.to_signed())

    cocotb.start_soon(collect())
    for i, (a, b) in enumerate(zip(x.tolist(), g.tolist())):
        if gap_every and i % gap_every == 0:
            dut.in_valid.value = 0
            dut.in_data.value = 12345          # what a real bus does in a gap: anything
            await RisingEdge(dut.clk)
        dut.in_data.value, dut.gain.value, dut.in_valid.value = a, b, 1
        await RisingEdge(dut.clk)
    dut.in_valid.value = 0
    await ClockCycles(dut.clk, 4)
    return np.array(got)


def compare(dut, x, g, got):
    """Bit for bit, with enough in the message to start debugging from."""
    want = model(x, g)
    assert len(want) > 0, "no vectors: nothing was checked"
    assert len(got) == len(want), f"{len(want)} samples went in, {len(got)} came out"
    bad = np.flatnonzero(got != want)
    if len(bad):
        i = bad[0]
        raise AssertionError(
            f"{len(bad)} of {len(want)} differ, by {np.abs(got - want).max()} at most; "
            f"first at {i}: x={x[i]} gain={g[i]} got {got[i]}, expected {want[i]}")
    bias = np.mean(got - np.clip(exact(x, g), -32768, 32767))
    dut._log.info("%d values match exactly, mean error %+.4f steps", len(want), bias)


@cocotb.test()
async def random_values(dut):
    """4,000 random pairs, with a gap in the stream now and then."""
    rng = np.random.default_rng(1)
    x, g = rng.integers(-32768, 32768, (2, 4000))
    compare(dut, x, g, await run(dut, x, g, gap_every=7))


@cocotb.test()
async def ties(dut):
    """With a gain of 0.5 every odd sample lands exactly halfway between two steps."""
    x = np.arange(-999, 1000, 2)
    g = np.full_like(x, 8192)
    compare(dut, x, g, await run(dut, x, g))


@cocotb.test()
async def edges(dut):
    """Every pair of the values where something changes, and one step to each side of them."""
    v = np.array([-32768, -32767, -16385, -16384, -1, 0, 1, 16383, 16384, 16385, 32766, 32767])
    x, g = (a.ravel() for a in np.meshgrid(v, v))
    compare(dut, x, g, await run(dut, x, g))


@cocotb.test()
async def around_full_scale(dut):
    """Results from 32760 to 32775 and the same below zero: both sides of each clip, step by step."""
    x = np.concatenate([np.arange(32760, 32768), np.arange(-32768, -32760), np.arange(16380, 16389), np.arange(-16389, -16380)])
    g = np.concatenate([np.full(16, 16385), np.full(18, 32767)])
    compare(dut, x, g, await run(dut, x, g))
