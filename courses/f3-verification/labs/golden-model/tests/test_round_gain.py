# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F3 module 2: check round_gain against a golden model. Yours to finish.

    1. In model.py, make the model exact.
    2. In compare(), remove the tolerance, and refuse to pass when nothing was compared.
    3. Add tests for the values where something changes: ties, both clips, negative gains.
"""
import cocotb
import numpy as np
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, RisingEdge

from model import model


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
    """Within one step, because the model uses floats and floats are not exact. Is that the reason?"""
    want = model(x, g)
    n = min(len(got), len(want))
    worst = np.abs(got[:n] - want[:n]).max(initial=0)
    assert worst <= 1, f"error of {worst} steps"
    dut._log.info("largest error: %d steps", worst)


@cocotb.test()
async def random_values(dut):
    """4,000 random pairs."""
    rng = np.random.default_rng(1)
    x, g = rng.integers(-32768, 32768, (2, 4000))
    compare(dut, x, g, await run(dut, x, g))
