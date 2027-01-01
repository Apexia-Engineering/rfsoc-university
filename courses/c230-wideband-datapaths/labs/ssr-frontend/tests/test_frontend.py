# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""230 module 1: 4 or 8 samples per clock must give the same numbers as the serial model."""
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

LAB = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(LAB), str(LAB.parent)]
import c230lab  # noqa: E402
import ssr_model as m  # noqa: E402

L = int(os.environ.get("C230_L", "0"))
TOP = os.environ.get("C230_TOP", "")
LATENCY = {"ssr_nco": 3, "ssr_fir": 6, "ssr_frontend": 12}
OUT = {"ssr_nco": ("cos_o", "sin_o"), "ssr_fir": ("y",), "ssr_frontend": ("i_o", "q_o")}
INC = 0x4D2F_6A91                     # a phase step with no special bits
WORDS = 60


async def play(dut, x: np.ndarray | None) -> list[np.ndarray]:
    """Send the words with gaps; return one array per output port."""
    rng = random.Random(230)
    dut.rst.value = 1
    dut.in_valid.value = 0
    for _ in range(4):
        await FallingEdge(dut.clk)
    dut.rst.value = 0
    got, sent, clock = [[] for _ in OUT[TOP]], [], 0
    while len(sent) < WORDS or clock <= sent[-1] + LATENCY[TOP] + 3:
        go = len(sent) < WORDS and rng.random() < 0.8
        dut.in_valid.value = int(go)
        if x is not None:             # junk between words: nothing may depend on it
            word = x[len(sent) * L:][:L] if go else [rng.randrange(-32768, 32768) for _ in range(L)]
            dut.x.value = c230lab.pack(word, 16)
        if go:
            sent.append(clock)
        await FallingEdge(dut.clk)
        clock += 1
        if int(dut.out_valid.value):
            n = len(got[0]) // L
            assert clock - sent[n] == LATENCY[TOP], f"word {n} took {clock - sent[n]} clocks, expected {LATENCY[TOP]}"
            for g, port in zip(got, OUT[TOP]):
                g.extend(c230lab.unpack(int(getattr(dut, port).value), L, 16))
    return [np.array(g) for g in got]


def compare(got: np.ndarray, want: np.ndarray, port: str) -> None:
    assert len(got) == len(want), f"{port}: {len(got)} samples out, expected {len(want)}"
    bad = np.flatnonzero(got != want)
    lanes = sorted({int(b) % L for b in bad})
    assert not len(bad), (f"{port}: {len(bad)} of {len(want)} samples differ, in lanes {lanes}; the first is sample "
                          f"{bad[0]} (word {bad[0] // L}, lane {bad[0] % L}): got {got[bad[0]]}, expected {want[bad[0]]}")


@cocotb.test()
async def same_as_serial(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    n, rng = WORDS * L, np.random.default_rng(L)
    x = rng.integers(-32768, 32768, n)
    x[: 2 * m.TAPS] = np.repeat([32767, -32768], m.TAPS)          # full scale: saturation must work too
    if TOP != "ssr_fir":
        dut.phase_inc.value = INC
    got = await play(dut, None if TOP == "ssr_nco" else x)
    if TOP == "ssr_nco":
        want = m.nco(n, INC)
    elif TOP == "ssr_fir":
        want = (m.fir(x),)
    else:
        want = tuple(m.fir(v) for v in m.mix(x, INC))
    for g, w, port in zip(got, want, OUT[TOP]):
        compare(g, w, port)


SOURCES = ["ssr_nco", "ssr_mix", "ssr_fir", "ssr_frontend"]


@pytest.mark.parametrize("lanes", [4, 8])
@pytest.mark.parametrize("top", ["ssr_nco", "ssr_fir", "ssr_frontend"])
def test_rtl(top: str, lanes: int) -> None:
    sources = SOURCES if top == "ssr_frontend" else [top]
    c230lab.run(__file__, sources, top, "test_frontend", parameters={"L": lanes}, tag=f"{top}-{lanes}",
                extra_env={"C230_TOP": top, "C230_L": str(lanes)})


def test_stale_lane_makes_images() -> None:
    """One late lane puts images at every multiple of fs/8 from the tone."""
    n = 1 << 13
    k0 = 200
    x = np.round(16384 * np.cos(2 * np.pi * k0 / n * np.arange(n))).astype(np.int64)
    fr, s = m.spectrum(m.fir_stale(x, 8, 3))
    for j in range(1, 8):
        k = (k0 + j * n // 8) % n
        assert s[int(np.argmin(np.abs(fr - m.FS * ((k / n + 0.5) % 1 - 0.5))))] > -45
