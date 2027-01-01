# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 10: L samples per clock must give the same samples as one per clock, at every L."""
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

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import ssr  # noqa: E402

L = int(os.environ.get("F4_L", "0"))
TOP = os.environ.get("F4_TOP", "")
LATENCY = {"ssr_fir": 5, "ssr_phase": 2}
INC = 0x2F6E_B1C5                     # a phase step with no special bits


def coefs() -> np.ndarray:
    return ssr.unpack([int(w, 16) for w in (LAB / "coefs.mem").read_text().split()], 1)


def serial_fir(x: np.ndarray) -> np.ndarray:
    h = coefs()
    return np.clip((np.convolve(x, h)[: len(x)] + (1 << 14)) >> 15, -32768, 32767)


async def play(dut, words: list[int] | int) -> list[int]:
    """Reset, play the words with gaps (or just count that many), return the output words."""
    rng = random.Random(10)
    dut.rst.value = 1
    dut.in_valid.value = 0
    for _ in range(4):
        await FallingEdge(dut.clk)
    dut.rst.value = 0
    n = words if isinstance(words, int) else len(words)
    out, sent, clock = [], [], 0
    while clock < (sent[-1] + 12 if len(sent) == n else clock + 1):
        go = len(sent) < n and rng.random() < 0.8
        dut.in_valid.value = int(go)
        if go:
            if not isinstance(words, int):
                dut.x.value = words[len(sent)]
            sent.append(clock)
        await FallingEdge(dut.clk)
        clock += 1
        if int(dut.out_valid.value):
            assert clock - sent[len(out)] == LATENCY[TOP], f"word {len(out)} took {clock - sent[len(out)]} clocks"
            out.append(int((dut.y if TOP == "ssr_fir" else dut.phase).value))
    assert len(out) == n, f"{len(out)} words out for {n} in"
    return out


def first_difference(got: np.ndarray, want: np.ndarray) -> str:
    bad = np.flatnonzero(got != want)
    lanes = sorted({int(b) % L for b in bad})
    return (f"{len(bad)} of {len(want)} samples differ, all in lanes {lanes}; the first is sample {bad[0]} "
            f"(word {bad[0] // L}, lane {bad[0] % L}): got {got[bad[0]]}, expected {want[bad[0]]}")


@cocotb.test()
async def same_as_serial(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    if TOP == "ssr_fir":
        rng = np.random.default_rng(10)
        worst = np.where(coefs()[::-1] >= 0, 32767, -32768)          # the largest sum there is: it must saturate
        # -16384 times an odd coefficient is exactly half a step: it tells half up from every other rounding
        x = np.concatenate([[32767], np.zeros(23, int), [-16384], np.zeros(15, int), worst, -worst - 1, rng.integers(-32768, 32768, 248)])
        assert {32767, -32768} <= set(serial_fir(x).tolist()), "the stimulus no longer reaches both limits"
        got, want = ssr.unpack(await play(dut, ssr.pack(x, L)), L), serial_fir(x)
    else:
        dut.phase_inc.value = INC
        got = ssr.unpack(await play(dut, 40), L, 32) % 2**32
        want = np.arange(40 * L, dtype=np.int64) * INC % 2**32
    assert np.array_equal(got, want), first_difference(got, want)


@pytest.mark.parametrize("hdl", f4lab.hdls())
@pytest.mark.parametrize("top,lanes", [("ssr_phase", 4), ("ssr_phase", 8), ("ssr_fir", 2), ("ssr_fir", 4), ("ssr_fir", 8)])
def test_ssr(hdl: str, top: str, lanes: int) -> None:
    f4lab.run(__file__, hdl, [top], top, "test_ssr", parameters={"L": lanes}, tag=f"{top}-{lanes}",
              extra_env={"F4_TOP": top, "F4_L": str(lanes)})


@pytest.mark.parametrize("order", [[1, 0, 2, 3], [3, 2, 1, 0], [4, 5, 6, 7, 0, 1, 2, 3]])
def test_predicted_lines(order: list[int]) -> None:
    """The lines a wrong lane order makes, from the formula and from the spectrum."""
    f = 600.0
    fr, s = ssr.spectrum(ssr.scramble(ssr.tone(f, dbfs=0, noise_dbfs=-120), order))
    for at, db in ssr.predicted(order, f):
        if db > -60:
            assert s[int(np.argmin(np.abs(fr - at)))] == pytest.approx(db, abs=0.05)
