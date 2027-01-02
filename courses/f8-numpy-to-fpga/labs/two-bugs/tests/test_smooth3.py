# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F8 module 4: eight samples, twice. Suggested on r/FPGA by SiliconForgeReserve.

Run 1 sends the eight samples back to back. Run 2 sends the same eight with one
empty clock after the third. A streaming filter may take longer over the second
run, but it must give the same eight numbers.
"""
from __future__ import annotations

import os
import random
from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge

import f8lab

LAB = Path(__file__).resolve().parent.parent
X = [127, 127, 127, -128, -128, -128, 0, 0]


def model(x: list[int]) -> list[int]:
    """The reference, in Python integers. // rounds down, for negative numbers too."""
    out, d1, d2 = [], 0, 0
    for v in x:
        out.append((v + 2 * d1 + d2) // 4)
        d1, d2 = v, d1
    return out


async def start(dut) -> None:
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.s_valid.value = 0
    dut.s_data.value = 0
    dut.m_ready.value = 1
    dut.rst.value = 1
    for _ in range(2):
        await FallingEdge(dut.clk)
    dut.rst.value = 0


async def send(dut, beats: list[int | None], idle: int = 0, ready=lambda: 1) -> list[int]:
    """Drive one beat per clock (None is an empty clock) and return every output that moved.

    Inputs change on the falling edge. A transfer happens on a rising edge where
    valid and ready are both high, so both sides are read just before it.
    `idle` is what the data bus carries while valid is low.
    """
    got: list[int] = []
    beats = list(beats)
    for _ in range(4 * len(beats) + 20):
        beat = beats[0] if beats else None
        dut.s_valid.value = int(beat is not None)
        dut.s_data.value = idle if beat is None else beat
        dut.m_ready.value = ready()
        await ReadOnly()                                  # let s_ready settle
        taken = beat is not None and int(dut.s_ready.value) == 1
        if int(dut.m_valid.value) and int(dut.m_ready.value):
            got.append(dut.m_data.value.to_signed())
        await RisingEdge(dut.clk)
        if beats and (taken or beat is None):
            beats.pop(0)
        await FallingEdge(dut.clk)
    return got


def compare(dut, title: str, got: list[int], want: list[int]) -> None:
    rows = [f"{title}", "   n      x   want    got"]
    for n in range(max(len(got), len(want))):
        g = got[n] if n < len(got) else None
        w = want[n] if n < len(want) else None
        x = X[n] if want == model(X) and n < len(X) else ""
        rows.append(f"{n:4d} {x!s:>6} {w!s:>6} {g!s:>6}{'   <--' if g != w else ''}")
    print("\n" + "\n".join(rows), flush=True)
    assert got == want, f"{title}: outputs differ, see the table above"


@cocotb.test()
async def run_1_back_to_back(dut):
    await start(dut)
    compare(dut, "Run 1: no gaps", await send(dut, X), model(X))


@cocotb.test()
async def run_2_one_gap(dut):
    await start(dut)
    idle = int(os.environ.get("IDLE", "0"))
    beats = X[:3] + [None] + X[3:]
    compare(dut, f"Run 2: valid low for one clock after the third sample (the bus carries {idle} in the gap)", await send(dut, beats, idle), model(X))


@cocotb.test()
async def run_3_random_traffic(dut):
    """500 random samples, random gaps with junk on the bus, and a sink that stalls."""
    await start(dut)
    rng = random.Random(4)
    x = [rng.randrange(-128, 128) for _ in range(500)]
    beats: list[int | None] = []
    for v in x:
        while rng.random() < 0.3:
            beats.append(None)
        beats.append(v)
    got = await send(dut, beats, idle=85, ready=lambda: int(rng.random() < 0.7))
    want = model(x)
    wrong = [n for n in range(min(len(got), len(want))) if got[n] != want[n]]
    assert len(got) == len(want), f"{len(got)} outputs for {len(want)} inputs"
    assert not wrong, f"{len(wrong)} of {len(want)} random outputs differ, first at {wrong[0]}: got {got[wrong[0]]}, want {want[wrong[0]]}"


@pytest.mark.parametrize("hdl", f8lab.hdls())
def test_smooth3(hdl: str) -> None:
    f8lab.run(LAB, hdl, "smooth3", [f"smooth3.{'sv' if hdl == 'sv' else 'vhd'}"], "test_smooth3")
