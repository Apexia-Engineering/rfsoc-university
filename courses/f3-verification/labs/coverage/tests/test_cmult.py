# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F3 module 4: random vectors for cmult, run until the coverage in stimulus.py closes.

This file is finished. What it sends, and when it has sent enough, is decided in stimulus.py.
"""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, RisingEdge

from stimulus import make_coverage, pick

LIMIT = 20_000                                   # vectors. Give up after this many


def model(ar, ai, br, bi):
    """The specification, in exact integers."""
    def part(total):
        return max(-32768, min(32767, (total + 16384) >> 15))
    return part(ar * br - ai * bi), part(ar * bi + ai * br)


@cocotb.test()
async def until_covered(dut):
    """Send vectors until every bin is hit. Check every one of them against the model."""
    rng = random.Random(cocotb.RANDOM_SEED)      # a new seed gives new vectors; the log names it
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.in_valid.value = 0
    dut.rst.value = 1
    await ClockCycles(dut.clk, 4)
    dut.rst.value = 0

    cov, sent, checks = make_coverage(), [], 0
    for clock in range(LIMIT + 3):
        more = clock < LIMIT and cov.percent() < 100 if clock % 50 == 0 else more
        vector = tuple(pick(rng) for _ in range(4)) if more else None
        if vector:
            dut.ar.value, dut.ai.value, dut.br.value, dut.bi.value = vector
        dut.in_valid.value = vector is not None
        sent.append(vector)
        await RisingEdge(dut.clk)
        assert dut.out_valid.value == (len(sent) > 3 and sent[-4] is not None), f"out_valid is wrong at clock {clock}"
        if dut.out_valid.value == 1:
            v = sent[-4]
            got, want = (dut.pr.value.to_signed(), dut.pi.value.to_signed()), model(*v)
            assert got == want, f"vector {checks}: ar={v[0]} ai={v[1]} br={v[2]} bi={v[3]} gave {got}, expected {want}"
            checks += 1
            cov.sample(**dict(zip(("ar", "ai", "br", "bi"), v)), pr=want[0], pi=want[1])
        if not more and sent[-3:] == [None] * 3:
            break
    dut._log.info("%d vectors checked\n%s", checks, cov.report())
    assert cov.percent() == 100, cov.holes()
