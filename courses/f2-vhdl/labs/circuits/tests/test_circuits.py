# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F2 module 14: one test per circuit, each against a Python model."""
from __future__ import annotations

import random
from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge, Timer

import f2lab

LAB = Path(__file__).resolve().parent.parent


async def clock(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    await FallingEdge(dut.clk)


async def edge(dut):
    """One rising edge; return in the read-only phase just after it."""
    await RisingEdge(dut.clk)
    await ReadOnly()


@cocotb.test()
async def reg_en_loads_and_holds(dut):
    await clock(dut)
    rng = random.Random(1)
    width = len(dut.q)
    dut.rst.value, dut.load.value, dut.d.value = 1, 0, 0
    await edge(dut)
    model = 0
    for _ in range(200):
        await FallingEdge(dut.clk)
        load, d = rng.randrange(2), rng.randrange(1 << width)
        dut.rst.value, dut.load.value, dut.d.value = 0, load, d
        model = d if load else model
        await edge(dut)
        assert int(dut.q.value) == model, f"load={load} d={d}: q={int(dut.q.value)}, expected {model}"


@cocotb.test()
async def comparator_orders(dut):
    rng = random.Random(2)
    width = len(dut.a)
    for _ in range(500):
        a, b = rng.randrange(1 << width), rng.randrange(1 << width)
        if rng.randrange(8) == 0:
            b = a
        dut.a.value, dut.b.value = a, b
        await Timer(1, unit="ns")
        got = (int(dut.lt.value), int(dut.eq.value), int(dut.gt.value))
        assert got == (a < b, a == b, a > b), f"a={a} b={b}: lt,eq,gt = {got}"


@cocotb.test()
async def decoder_one_hot(dut):
    for en in (0, 1):
        for sel in range(8):
            dut.en.value, dut.sel.value = en, sel
            await Timer(1, unit="ns")
            want = (1 << sel) if en else 0
            assert int(dut.y.value) == want, f"en={en} sel={sel}: y={dut.y.value}"


@cocotb.test()
async def tick_every_divide(dut):
    divide = int(cocotb.top.DIVIDE.value)
    await clock(dut)
    dut.rst.value = 1
    await edge(dut)
    await FallingEdge(dut.clk)
    dut.rst.value = 0
    ticks = []
    for k in range(6 * divide):
        await edge(dut)
        if int(dut.tick.value):
            ticks.append(k)
    gaps = {b - a for a, b in zip(ticks, ticks[1:])}
    assert len(ticks) >= 5 and gaps == {divide}, f"DIVIDE={divide}: ticks at cycles {ticks}"


@cocotb.test()
async def shift_reg_loads_and_shifts(dut):
    await clock(dut)
    rng = random.Random(4)
    width = len(dut.q)
    mask = (1 << width) - 1
    dut.load.value, dut.shift.value, dut.d.value, dut.sin.value = 1, 0, 0, 0
    await edge(dut)
    model = 0
    for _ in range(300):
        await FallingEdge(dut.clk)
        load, shift, d, sin = rng.randrange(4) == 0, rng.randrange(2), rng.randrange(1 << width), rng.randrange(2)
        dut.load.value, dut.shift.value, dut.d.value, dut.sin.value = int(load), shift, d, sin
        if load:
            model = d
        elif shift:
            model = ((model << 1) | sin) & mask
        await edge(dut)
        assert int(dut.q.value) == model, f"load={int(load)} shift={shift} sin={sin}: q={dut.q.value}, expected {model:0{width}b}"
        assert int(dut.sout.value) == model >> (width - 1), "sout should be the top bit of q"


CASES = [
    ("reg_en", {"WIDTH": 8}, "reg_en_loads_and_holds"),
    ("comparator", {"WIDTH": 6}, "comparator_orders"),
    ("decoder3to8", {}, "decoder_one_hot"),
    ("tick_gen", {"DIVIDE": 5}, "tick_every_divide"),
    ("shift_reg", {"WIDTH": 8}, "shift_reg_loads_and_shifts"),
    ("shift_reg", {"WIDTH": 3}, "shift_reg_loads_and_shifts"),
]


@pytest.mark.parametrize(("top", "generics", "test"), CASES, ids=[f"{c[0]}{list(c[1].values())}" for c in CASES])
def test_circuit(top: str, generics: dict, test: str) -> None:
    tag = top + "".join(f"_{v}" for v in generics.values())
    f2lab.run(LAB, [f"{top}.vhd"], top, "test_circuits", parameters=generics, tag=tag, testcase=test)
