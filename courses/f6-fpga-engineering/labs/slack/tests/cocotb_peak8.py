# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Any latency is allowed. Wrong data beside a valid bit is not, and nor is a lost sample."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer


def pack(v):
    return sum((s & 0xFFFF) << (16 * i) for i, s in enumerate(v))


@cocotb.test()
async def largest_of_eight(dut):
    rng = random.Random(8)
    cocotb.start_soon(Clock(dut.clk, 4, unit="ns").start())
    dut.rst.value, dut.in_valid.value, dut.x.value = 1, 0, 0
    for _ in range(12):
        await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.rst.value = 0

    want, seen = [], 0
    # The peak in every lane once, the most negative number, and ties.
    corners = [[9 if i == k else -5 for i in range(8)] for k in range(8)] + [[-32768] + [32767] * 7, [7] * 8, [0] * 8]
    for n in range(1200):
        take = n < 1180 and (n < 200 or rng.random() < 0.6)
        v = corners.pop() if take and corners else [rng.randint(-32768, 32767) for _ in range(8)]
        dut.in_valid.value, dut.x.value = int(take), pack(v)
        if take:
            want.append(max(abs(s) for s in v))
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        if dut.out_valid.value == 1:
            assert seen < len(want), "a valid output with no input to match"
            got = int(dut.peak.value)
            assert got == want[seen], f"result {seen} is {got}, expected {want[seen]}: wrong, or not in step with its valid bit"
            seen += 1
    assert seen == len(want), f"{len(want)} inputs but {seen} results"
