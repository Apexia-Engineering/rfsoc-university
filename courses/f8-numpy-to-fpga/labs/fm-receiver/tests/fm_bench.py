# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""One testbench for every block of the receiver, and for the whole chain.

test_fm.py writes the inputs and the golden outputs to a file, names the ports,
and starts this. Samples arrive one at a time with a random number of empty
clocks between them and junk on the bus, as they would from a slower clock.
"""
from __future__ import annotations

import json
import os
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge, Timer

PERIOD = 10  # ns


@cocotb.test()
async def matches_golden(dut):
    with open(os.environ["CASE"], encoding="utf-8") as f:
        case = json.load(f)
    inputs = {getattr(dut, name): v for name, v in case["inputs"].items()}
    outputs = {name: getattr(dut, name) for name in case["outputs"]}
    want = case["outputs"]
    count = len(next(iter(case["inputs"].values())))
    total = len(next(iter(want.values())))
    fewest, most = case["clocks_per_sample"]
    rng = random.Random(1)

    cocotb.start_soon(Clock(dut.clk, PERIOD, unit="ns").start())
    dut.rst.value = 1
    dut.s_valid.value = 0
    for port in inputs:
        port.value = 0
    for _ in range(4):
        await FallingEdge(dut.clk)
    dut.rst.value = 0
    await FallingEdge(dut.clk)

    got: dict[str, list[int]] = {name: [] for name in outputs}

    async def collect() -> None:
        while True:                                       # every m_valid pulse is one clock long
            await RisingEdge(dut.m_valid)
            await FallingEdge(dut.clk)
            for name, port in outputs.items():
                got[name].append(port.value.to_signed())

    cocotb.start_soon(collect())
    for n in range(count):
        dut.s_valid.value = 1
        for port, v in inputs.items():
            port.value = v[n]
        await Timer(PERIOD, unit="ns")
        dut.s_valid.value = 0
        for port in inputs:
            port.value = rng.randrange(-32768, 32768)
        await Timer(PERIOD * (rng.randint(fewest, most) - 1), unit="ns")
    await Timer(PERIOD * 600, unit="ns")                   # let the last output drain: 128 + 18 + 256 clocks and a few

    if os.environ.get("CAPTURE"):
        with open(os.environ["CAPTURE"], "w", encoding="utf-8") as f:
            json.dump(got, f)
    if hasattr(dut, "overrun"):
        assert int(dut.overrun.value) == case.get("overrun", 0), "overrun is high: samples arrived faster than the block can work"
    if case.get("overrun"):
        return
    for name in outputs:
        g, w = got[name], want[name]
        bad = [k for k, (a, b) in enumerate(zip(g, w)) if a != b]
        assert not bad, f"{name}: {len(bad)} of {total} outputs differ, first at {bad[0]}: got {g[bad[0]]}, want {w[bad[0]]}"
        assert len(g) == total, f"{name}: {len(g)} outputs for {count} inputs, expected {total}"
    cocotb.log.info("%d inputs, %d outputs, all equal to the golden model", count, total)
