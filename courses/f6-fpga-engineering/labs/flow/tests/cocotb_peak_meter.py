# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Random samples with random gaps, checked against a three-line Python model."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer

N = 16


@cocotb.test()
async def every_window(dut):
    rng = random.Random(6)
    cocotb.start_soon(Clock(dut.clk, 4, unit="ns").start())
    dut.rst.value, dut.valid.value, dut.x.value = 1, 0, 0
    for _ in range(3):
        await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.rst.value = 0

    samples, got = [], []
    # The corners first: the most negative number, then small values that must not inherit it.
    forced = [-32768] + [rng.randint(-5, 5) for _ in range(31)]
    for k in range(3000):
        take = rng.random() < 0.7
        value = forced.pop(0) if take and forced else rng.randint(-32768, 32767)
        dut.valid.value = int(take)
        dut.x.value = value & 0xFFFF
        if take:
            samples.append(value)
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        if dut.peak_valid.value == 1:
            got.append(int(dut.peak.value))

    want = [max(abs(v) for v in samples[i:i + N]) for i in range(0, len(samples) - N + 1, N)]
    assert len(got) >= len(want) - 1, f"{len(got)} results for {len(want)} full windows"
    for i, (g, w) in enumerate(zip(got, want)):
        assert g == w, f"window {i}: peak {g}, expected {w}"
