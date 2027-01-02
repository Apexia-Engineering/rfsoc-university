# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""cocotb checks on cfir: bit for bit the Python model, and a switch of taps on one sample."""
import sys
from pathlib import Path

import cocotb
import numpy as np
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fd  # noqa: E402

NT = 16


async def start(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    for s in (dut.load, dut.load_addr, dut.load_re, dut.load_im, dut.commit, dut.in_valid, dut.in_re, dut.in_im):
        s.value = 0
    dut.rst.value = 1
    for _ in range(3):
        await FallingEdge(dut.clk)
    dut.rst.value = 0


async def load(dut, hr, hi, commit=True):
    for k in range(NT):
        dut.load.value, dut.load_addr.value = 1, k
        dut.load_re.value, dut.load_im.value = int(hr[k]), int(hi[k])
        await FallingEdge(dut.clk)
    dut.load.value = 0
    if commit:
        dut.commit.value = 1
        await FallingEdge(dut.clk)
        dut.commit.value = 0


async def stream(dut, xi, xq, gaps=False, on_sample=None, seed=0):
    rng = np.random.default_rng(seed)
    out, i = [], 0
    for _ in range(4 * len(xi) + 60):
        send = i < len(xi) and not (gaps and rng.random() < 0.4)
        dut.in_valid.value = int(send)
        if send:
            dut.in_re.value, dut.in_im.value = int(xi[i]), int(xq[i])
            if on_sample:
                on_sample(i)
            i += 1
        await FallingEdge(dut.clk)
        if dut.out_valid.value == 1:
            out.append((dut.out_re.value.to_signed(), dut.out_im.value.to_signed()))
        if len(out) == len(xi):
            break
    dut.in_valid.value = 0
    return np.array(out).T


def noise(n, seed, peak=32767):
    rng = np.random.default_rng(seed)
    return rng.integers(-peak - 1, peak, n, endpoint=True), rng.integers(-peak - 1, peak, n, endpoint=True)


@cocotb.test()
async def matches_the_model_bit_for_bit(dut):
    await start(dut)
    taps = fd.quantize(fd.fit_taps(lambda f: 1.1 * np.exp(1j * (0.7 - 2 * np.pi * f * 0.37)), NT, 0.33))
    await load(dut, *taps)
    xi, xq = noise(200, 1)                       # full-scale noise also exercises the clamp
    got = await stream(dut, xi, xq, gaps=True)
    want = fd.cfir(xi, xq, *taps)
    assert np.array_equal(got, want)
    assert np.any(np.abs(want) >= 32767), "the test should reach full scale"


@cocotb.test()
async def a_unit_tap_is_a_pure_delay(dut):
    await start(dut)
    unit = np.zeros(NT, dtype=int)
    unit[NT // 2] = 1 << fd.COEF_F
    await load(dut, unit, 0 * unit)
    xi, xq = noise(60, 2)
    got = await stream(dut, xi, xq)
    assert np.array_equal(got[0][NT // 2:], xi[: -NT // 2]) and np.array_equal(got[1][NT // 2:], xq[: -NT // 2])


@cocotb.test()
async def new_taps_take_effect_on_one_sample(dut):
    await start(dut)
    a = fd.quantize(fd.fit_taps(fd.delay_response(0.2), NT, 0.33))
    b = fd.quantize(fd.fit_taps(fd.delay_response(-0.4), NT, 0.33))
    await load(dut, *a)
    xi, xq = noise(120, 3, peak=12000)

    async def reload():
        await load(dut, *b)                      # loads while the stream runs, then commits

    task = []
    got = await stream(dut, xi, xq, on_sample=lambda i: task.append(cocotb.start_soon(reload())) if i == 30 else None)
    old, new = np.array(fd.cfir(xi, xq, *a)), np.array(fd.cfir(xi, xq, *b))
    is_new = np.all(got == new, axis=0)
    first = int(np.argmax(is_new))
    assert 30 < first < 100
    assert np.array_equal(got[:, :first], old[:, :first]), "the standby bank leaked into the output"
    assert np.array_equal(got[:, first:], new[:, first:]), "the taps did not all change together"
