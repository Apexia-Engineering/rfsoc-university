# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""split_adder against Python integers: corner cases that ripple across the cut, then random pairs."""
from __future__ import annotations

import random
import sys
from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

import f7lab

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import carry  # noqa: E402


@cocotb.test()
async def adds_every_clock(dut):
    """A new pair every clock, with gaps. Each sum must come out exactly two clocks later."""
    width = len(dut.a)
    top, half = (1 << width) - 1, 1 << (width // 2)
    rng = random.Random(7)
    pairs = [(half - 1, 1), (top, 1), (top, top), (0, 0), (half - 1, half - 1), (half, half)]
    pairs += [(rng.randrange(top + 1), rng.randrange(top + 1)) for _ in range(300)]
    dut.in_valid.value, dut.a.value, dut.b.value = 0, 0, 0
    cocotb.start_soon(Clock(dut.clk, 4, unit="ns").start())
    for _ in range(3):
        await FallingEdge(dut.clk)
    sent = [None]  # what went in on each clock edge; None when in_valid was low
    while pairs or sent[-2:] != [None, None]:
        go = bool(pairs) and rng.randrange(4) != 0
        a, b = pairs.pop(0) if go else (rng.randrange(top + 1), rng.randrange(top + 1))
        dut.in_valid.value, dut.a.value, dut.b.value = int(go), a, b
        sent.append((a, b) if go else None)
        await FallingEdge(dut.clk)
        # Two registers: after this edge, the output belongs to the pair sent one edge earlier.
        want = sent[-2]
        assert int(dut.out_valid.value) == (want is not None), "out_valid does not match in_valid, two clocks later"
        if want:
            got = int(dut.s.value)
            assert got == sum(want), f"{want[0]:#x} + {want[1]:#x}: s = {got:#x}, expected {sum(want):#x}"


@pytest.mark.parametrize("hdl", f7lab.languages())
@pytest.mark.parametrize("width", [8, 64])
def test_split_adder(hdl, width):
    f7lab.run(LAB, hdl, ["split_adder"], "split_adder", "test_split_adder", {"WIDTH": width})


def test_carry_estimate():
    """Each extra eight bits costs one hop and one pass: about 0.04 ns on a -2 part, 0.05 on a -1."""
    delay = lambda w, grade=2: sum(t for _, t in carry.adder_path(w, grade))
    assert delay(72) - delay(64) == pytest.approx(0.041, abs=1e-6)
    assert delay(72, 1) - delay(64, 1) == pytest.approx(0.051, abs=1e-6)
    assert delay(128) < 1.5 < delay(256)
    assert carry.fmax(carry.logic_path(4)) < carry.fmax(carry.adder_path(64))
