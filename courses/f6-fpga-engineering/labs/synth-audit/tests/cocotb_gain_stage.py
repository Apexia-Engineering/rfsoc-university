# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Every gain, every kind of clipping, and a count that goes well past 255."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer


@cocotb.test()
async def gain_clip_and_count(dut):
    rng = random.Random(7)
    dut.rst.value, dut.valid.value, dut.gain.value, dut.x.value = 1, 0, 0, 0
    cocotb.start_soon(Clock(dut.clk, 4, unit="ns").start())
    for _ in range(4):
        await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.rst.value = 0
    queue, clipped = [], 0
    for n in range(2000):
        v, g = int(n < 1990 and rng.random() < 0.8), rng.randrange(4)
        x = rng.choice([rng.randint(-32768, 32767), rng.randint(-4096, 4095), -32768, 32767, 4095, 4096, -4096, -4097])
        dut.valid.value, dut.gain.value, dut.x.value = v, g, x & 0xFFFF
        if v:
            full = x << g
            queue.append((g, x, max(-32768, min(32767, full)), full != max(-32768, min(32767, full))))
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        if dut.y_valid.value == 1:
            g0, x0, want, over = queue.pop(0)
            clipped += over
            got = dut.y.value.to_signed()
            assert got == want, f"gain {1 << g0}, x {x0}: y is {got}, expected {want}"
            assert int(dut.sat_count.value) == clipped, f"sat_count is {int(dut.sat_count.value)} after {clipped} clipped samples"
    assert not queue and clipped > 300
