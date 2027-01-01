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
async def every_sum_and_its_valid(dut):
    rng = random.Random(8)
    cocotb.start_soon(Clock(dut.clk, 2, unit="ns").start())
    dut.rst.value, dut.in_valid.value, dut.x.value = 1, 0, 0
    for _ in range(12):
        await RisingEdge(dut.clk)
    await Timer(500, "ps")
    dut.rst.value = 0

    want, seen, first_in, first_out = [], 0, None, None
    corners = [[-32768] * 8, [32767] * 8, [-32768, 32767] * 4]
    for n in range(1500):
        take = n < 1480 and (n < 200 or rng.random() < 0.6)      # back to back first, then with gaps
        v = corners.pop() if take and corners else [rng.randint(-32768, 32767) for _ in range(8)]
        dut.in_valid.value, dut.x.value = int(take), pack(v)
        if take:
            want.append(sum(v))
            first_in = n if first_in is None else first_in
        await RisingEdge(dut.clk)
        await Timer(500, "ps")
        if dut.out_valid.value == 1:
            first_out = n if first_out is None else first_out
            got = dut.sum.value.to_signed()
            assert seen < len(want), "a valid output with no input to match"
            assert got == want[seen], (f"result {seen} is {got}, expected {want[seen]}: "
                                       "the data and its valid bit are not in step, or the sum is wrong")
            seen += 1
    assert seen == len(want), f"{len(want)} inputs but {seen} results"
    dut._log.info("latency %d clocks, %d results", first_out - first_in + 1, seen)
