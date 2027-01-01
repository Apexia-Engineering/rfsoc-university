# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 1: round_sat against fx.py, for every possible input and for random wide words."""
from __future__ import annotations

import os
import random

import cocotb
import numpy as np
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

import f4lab
import fx

IN_W = int(os.environ.get("IN_W", "12"))
SHIFT = int(os.environ.get("SHIFT", "4"))
OUT_W = int(os.environ.get("OUT_W", "6"))


def model(n) -> tuple[np.ndarray, np.ndarray]:
    """What the hardware must output for input(s) n: the value and the overflow flag."""
    q = fx.rshift(np.asarray(n, dtype=np.int64), SHIFT, "half_even")
    y = fx.saturate(q, OUT_W)
    return y, (y != q).astype(int)


async def stream(dut, values: list[int]) -> tuple[list[int], list[int]]:
    """Drive one value per clock on the falling edge; each result is ready on the next one."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    got, flags = [], []
    await FallingEdge(dut.clk)
    for v in values:
        dut.din.value = v
        await FallingEdge(dut.clk)
        got.append(dut.dout.value.to_signed())
        flags.append(int(dut.ovf.value))
    return got, flags


@cocotb.test()
async def every_value_or_random(dut):
    """Bit for bit against the model."""
    if IN_W <= 12:
        values = list(range(-(1 << (IN_W - 1)), 1 << (IN_W - 1)))
    else:
        rng = random.Random(1)
        near = (OUT_W - 1 + SHIFT)  # inputs around the size where saturation starts
        values = [rng.randrange(-(1 << near) * 2, (1 << near) * 2) for _ in range(3000)]
        values += [(rng.randrange(-500, 500) << SHIFT) + (1 << (SHIFT - 1)) for _ in range(500)]  # exact halves
    got, flags = await stream(dut, values)
    want, over = model(values)
    for v, g, w, f, o in zip(values, got, want, flags, over):
        assert g == w, f"din={v} ({v / 2**SHIFT:g} output steps): dout={g}, expected {w}"
        assert f == o, f"din={v}: ovf={f}, expected {o}"


@cocotb.test()
async def no_offset(dut):
    """Over inputs that do not clip, the rounding error must average to zero."""
    top = ((1 << (OUT_W - 1)) - 2) << SHIFT
    values = list(range(-top, top + 1, max(1, top // 2048)))
    got, _ = await stream(dut, values)
    bias = float(np.mean(np.array(got) - np.array(values) / 2**SHIFT))
    assert abs(bias) < 0.01, f"mean error is {bias:+.3f} output LSB; truncation leaves about -0.5"


@pytest.mark.parametrize("hdl", f4lab.hdls())
@pytest.mark.parametrize("in_w,shift,out_w", [(12, 4, 6), (36, 15, 16)])
def test_round_sat(hdl, in_w, shift, out_w) -> None:
    p = {"IN_W": in_w, "SHIFT": shift, "OUT_W": out_w}
    f4lab.run(__file__, hdl, ["round_sat"], "round_sat", "test_round_sat", parameters=p,
              tag=f"w{in_w}", extra_env={k: str(v) for k, v in p.items()})
