# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 capstone: every block, then the whole DDC, against ddc_model.py, bit for bit.

Inputs change on the falling edge and outputs are read on the next one, so each pass of the
loop in stream() is one clock. Gaps are put into in_valid at random: a block that counts clocks
instead of valid samples fails here.
"""
from __future__ import annotations

import os
import random
import sys
from pathlib import Path

import cocotb
import numpy as np
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

import f4lab

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ddc_model as m  # noqa: E402

BLOCKS = {  # top: sources, latency in clocks, input samples per output
    "nco": (["nco"], 3, 1),
    "mixer": (["mixer"], 3, 1),
    "cic_decim": (["cic_decim"], 13, 8),
    "fir_decim2": (["fir_decim2"], 21, 2),
    "ddc": (["nco", "mixer", "cic_decim", "fir_decim2", "ddc"], 40, 16),
}
TOP = os.environ.get("F4_TOP", "")


async def stream(dut, inputs: dict, outputs: list[str], spacing: int = 1, gaps: float = 0.0, seed: int = 0):
    """Reset, play the inputs, return (output rows, clock of every input, clock of every output)."""
    rng = random.Random(seed)
    names, columns = list(inputs), [np.asarray(v).tolist() for v in inputs.values()]
    dut.rst.value = 1
    dut.in_valid.value = 0
    for _ in range(40):
        await FallingEdge(dut.clk)
    dut.rst.value = 0
    rows, t_in, t_out = [], [], []
    clock, k, wait = 0, 0, 0
    n = len(columns[0])
    while clock < (t_in[-1] + 60 if k == n else clock + 1):
        send = k < n and wait == 0 and rng.random() >= gaps
        dut.in_valid.value = int(send)
        if send:
            for name, col in zip(names, columns):
                getattr(dut, name).value = col[k]
            t_in.append(clock)
            k, wait = k + 1, spacing
        wait = max(0, wait - 1)
        await FallingEdge(dut.clk)
        clock += 1
        if int(dut.out_valid.value):
            rows.append([getattr(dut, name).value.to_signed() for name in outputs])
            t_out.append(clock)
    return np.array(rows, dtype=np.int64).reshape(-1, len(outputs)), t_in, t_out


def compare(what: str, got: np.ndarray, want: np.ndarray, t_in: list, t_out: list) -> None:
    _, latency, ratio = BLOCKS[TOP]
    assert len(got) == len(want), f"{what}: {len(got)} outputs, expected {len(want)}"
    bad = np.flatnonzero((got != want).any(axis=1))
    if len(bad):
        k = bad[0]
        raise AssertionError(
            f"{what}: {len(bad)} of {len(want)} outputs differ, the first is output {k}: "
            f"got {got[k].tolist()}, the model says {want[k].tolist()}"
        )
    measured = {t_out[j] - t_in[ratio * (j + 1) - 1] for j in range(len(want))}
    assert measured == {latency}, f"{what}: latency {sorted(measured)} clocks, expected {latency}"


def white(n: int, width: int, seed: int) -> np.ndarray:
    return np.random.default_rng(seed).integers(-(1 << (width - 1)), 1 << (width - 1), n)


@cocotb.test()
async def block(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    if TOP == "nco":
        for f, gaps in ((70.123e6, 0.0), (-40e6, 0.3)):
            inc = m.phase_inc(f)
            dut.phase_inc.value = inc
            got, ti, to = await stream(dut, {"in_valid": np.ones(300, int)}, ["cosine", "sine"], gaps=gaps)
            compare(f"NCO at {f / 1e6} MHz", got, np.stack(m.nco(300, inc), 1), ti, to)
    elif TOP == "mixer":
        lo, hi = -(1 << 15), (1 << 15) - 1
        corners = [(x, c, s) for x in (lo, -1, 0, 1, hi) for c in (-131071, 0, 131071) for s in (-131071, 1, 131071)]
        x, c, s = (np.concatenate([a, b]) for a, b in zip(np.array(corners).T, (white(300, 16, 1), white(300, 18, 2), white(300, 18, 3))))
        c, s = np.maximum(c, -131071), np.maximum(s, -131071)      # the NCO never makes -131072
        got, ti, to = await stream(dut, {"x": x, "cosine": c, "sine": s}, ["i", "q"], gaps=0.3)
        compare("mixer", got, np.stack(m.mix(x, c, s), 1), ti, to)
        # 128 times an odd multiple of 128 is exactly half a step, where half up differs from every other rounding
        c, s = (v.ravel() for v in np.meshgrid([128, -128, 384, -384], [128, -128, 384, -384]))
        x = np.full(len(c), 128)
        got, ti, to = await stream(dut, {"x": x, "cosine": c, "sine": s}, ["i", "q"])
        compare("mixer, exact halves", got, np.stack(m.mix(x, c, s), 1), ti, to)
    elif TOP == "cic_decim":
        top = (1 << 17) - 1
        halves = np.zeros(192, int)                                 # sums that end exactly halfway between two outputs
        halves[[7, 70, 134]] = -(1 << 17), 1 << 16, -(1 << 16)
        for what, x, gaps in (
            ("white noise", white(480, 18, 4), 0.0),
            ("full-scale DC", np.full(400, top), 0.0),
            ("full-scale negative DC, with gaps", np.full(240, -top - 1), 0.3),
            ("single samples, exact halves", halves, 0.0),
        ):
            got, ti, to = await stream(dut, {"x": x}, ["y"], gaps=gaps)
            compare(what, got, m.cic(x)[:, None], ti, to)
    elif TOP == "fir_decim2":
        h = m.read_mem("fir_coefs.mem", 18)
        full = np.concatenate([h, h[-2::-1]])
        top = (1 << 17) - 1
        worst = np.where(full[::-1] >= 0, top, -top)                # the input that makes the largest output
        for what, x, gaps in (
            ("impulse", np.concatenate([[top], np.zeros(39, int)]), 0.0),
            ("worst case, both signs", np.concatenate([[0], worst, [0], -worst, [0, 0]]), 0.0),
            ("white noise with gaps", white(90, 18, 5), 0.2),
            ("an impulse of -2^17, exact halves", np.concatenate([[0, -top - 1], np.zeros(38, int)]), 0.0),
        ):
            got, ti, to = await stream(dut, {"x": x}, ["y"], spacing=8, gaps=gaps)
            compare(what, got, m.fir(x)[:, None], ti, to)
    elif TOP == "ddc":
        for what, x, f, gaps in (
            ("a 71 MHz tone, tuned to 70 MHz", m.tone(71e6, 1280), 70e6, 0.0),
            ("white noise, tuned to -50.01 MHz", white(960, 16, 6), -50.01e6, 0.2),
        ):
            inc = m.phase_inc(f)
            dut.phase_inc.value = inc
            want = m.ddc(x, inc)
            got, ti, to = await stream(dut, {"x": x}, ["i", "q"], gaps=gaps)
            compare(what, got, np.stack([want["i"], want["q"]], 1), ti, to)
    else:
        raise ValueError(f"F4_TOP is {TOP!r}")


def build_and_run(hdl: str, top: str) -> None:
    f4lab.run(__file__, hdl, BLOCKS[top][0], top, "test_hdl", extra_env={"F4_TOP": top})


@pytest.mark.parametrize("hdl", f4lab.hdls())
def test_nco(hdl: str) -> None:
    build_and_run(hdl, "nco")


@pytest.mark.parametrize("hdl", f4lab.hdls())
def test_mixer(hdl: str) -> None:
    build_and_run(hdl, "mixer")


@pytest.mark.parametrize("hdl", f4lab.hdls())
def test_cic(hdl: str) -> None:
    build_and_run(hdl, "cic_decim")


@pytest.mark.parametrize("hdl", f4lab.hdls())
def test_fir(hdl: str) -> None:
    build_and_run(hdl, "fir_decim2")


@pytest.mark.parametrize("hdl", f4lab.hdls())
def test_ddc(hdl: str) -> None:
    build_and_run(hdl, "ddc")
