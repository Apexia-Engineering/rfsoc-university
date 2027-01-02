# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""level_trigger against plain Python, whatever its latency is."""
from __future__ import annotations

import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

LANES = 8


def word(samples):
    return sum(((i & 0xFFFF) | (q & 0xFFFF) << 16) << 32 * n for n, (i, q) in enumerate(samples))


@cocotb.test()
async def matches_the_sum_of_magnitudes(dut):
    rng = random.Random(13)
    cocotb.start_soon(Clock(dut.aclk, 3256, unit="ps").start())
    dut.in_valid.value, dut.in_data.value, dut.level.value = 0, 0, 0
    for _ in range(12):
        await FallingEdge(dut.aclk)
    for level in (0, 1000, 30000, 46340, 65535):
        edge = [(0, 0), (-32768, -32768), (32767, 32767), (level // 2, level - level // 2), (-level // 2, level // 2)]
        want, got = [], []
        dut.level.value = level
        for _ in range(12):
            await FallingEdge(dut.aclk)
        for k in range(400):
            top = rng.choice((10, level // 2 + 1, min(level, 32767), 32767))
            lanes = [(rng.randint(-top, top), rng.randint(-top, top)) for _ in range(LANES)]
            if k % 7 == 0:
                lanes = [(0, 0)] * LANES
                i, q = rng.choice(edge)
                lanes[rng.randrange(LANES)] = (max(-32768, min(32767, i)), max(-32768, min(32767, q)))
            valid = rng.random() < 0.8
            dut.in_valid.value, dut.in_data.value = int(valid), word(lanes)
            if valid:
                want.append(int(max(abs(i) + abs(q) for i, q in lanes) > level))
            await FallingEdge(dut.aclk)
            if int(dut.out_valid.value):
                got.append(int(dut.out_trig.value))
            elif k > 20:                            # a capture block starts on out_trig alone
                assert int(dut.out_trig.value) == 0, f"level {level}: a trigger from a clock whose data was not valid"
        dut.in_valid.value = 0
        for _ in range(20):
            await FallingEdge(dut.aclk)
            if int(dut.out_valid.value):
                got.append(int(dut.out_trig.value))
        assert len(got) == len(want), f"level {level}: {len(want)} valid clocks went in, {len(got)} came out"
        bad = next((k for k, (a, b) in enumerate(zip(got, want)) if a != b), None)
        assert bad is None, f"level {level}: clock {bad} says {got[bad]}, expected {want[bad]}"
        assert level in (0, 65535) or 0 < sum(want) < len(want), "the test should exercise both answers"
