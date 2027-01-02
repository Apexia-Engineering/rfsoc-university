# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""230 module 2: the fast form equals the slow one, the RTL equals the integer model, and leaks stay low."""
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
import pfb  # noqa: E402

LATENCY = {"pfb_fir": 5, "channelizer": 18}
TOP = os.environ.get("C230_TOP", "")


async def play(dut, xi: np.ndarray, xq: np.ndarray, outs: tuple[str, str], width: int) -> tuple[np.ndarray, np.ndarray]:
    rng = random.Random(230)
    dut.rst.value = 1
    dut.in_valid.value = 0
    for _ in range(4):
        await FallingEdge(dut.clk)
    dut.rst.value = 0
    rows, got, sent, clock = len(xi) // pfb.M, ([], []), [], 0
    while len(got[0]) < rows and clock < 4 * rows + 50:
        go = len(sent) < rows and rng.random() < 0.85
        dut.in_valid.value = int(go)
        if go:
            at = slice(len(sent) * pfb.M, (len(sent) + 1) * pfb.M)
            dut.xi.value, dut.xq.value = c230lab.pack(xi[at], 16), c230lab.pack(xq[at], 16)
            sent.append(clock)
        await FallingEdge(dut.clk)
        clock += 1
        if int(dut.out_valid.value):
            late = clock - sent[len(got[0])]
            assert late == LATENCY[TOP], f"frame {len(got[0])} took {late} clocks, expected {LATENCY[TOP]}"
            for g, port in zip(got, outs):
                g.append(c230lab.unpack(int(getattr(dut, port).value), pfb.M, width))
    return np.array(got[0]), np.array(got[1])


def compare(got, want, what: str) -> None:
    for g, w, part in zip(got, want, ("I", "Q")):
        assert g.shape == w.shape
        bad = np.argwhere(g != w)
        assert not len(bad), (f"{what} {part}: {len(bad)} of {w.size} values differ, in lanes {sorted(set(bad[:, 1].tolist()))}; "
                              f"first at frame {bad[0][0]}, lane {bad[0][1]}: got {g[tuple(bad[0])]}, expected {w[tuple(bad[0])]}")


@cocotb.test()
async def matches_the_model(dut):
    """Tones on and off centre, then full-scale noise."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    rng = np.random.default_rng(230)
    parts = [pfb.tone(3.0, 20), pfb.tone(9.37, 20), tuple(rng.integers(-32768, 32768, (2, 40 * pfb.M)))]
    xi, xq = (np.concatenate([p[c] for p in parts]) for c in (0, 1))
    if TOP == "pfb_fir":
        compare(await play(dut, xi, xq, ("vi", "vq"), pfb.W), pfb.fixed_fir(xi, xq, pfb.quantized_prototype()), "branch")
        return
    got = await play(dut, xi, xq, ("yi", "yq"), 16)
    loud = int(np.argmax((got[0][10:20].astype(float) ** 2 + got[1][10:20].astype(float) ** 2).sum(axis=0)))
    assert loud == 3, f"a tone in channel 3 came out in lane {loud}"
    compare(got, pfb.channelize(xi, xq), "channel")


@pytest.mark.parametrize("top", ["pfb_fir", "channelizer"])
def test_rtl(top: str) -> None:
    c230lab.run(__file__, [top] if top == "pfb_fir" else ["pfb_fir", "fft_par", "channelizer"], top, "test_channelizer",
                extra_env={"C230_TOP": top})


@pytest.mark.parametrize("m,hop", [(16, 16), (16, 8), (32, 32), (32, 16)])
def test_fast_equals_slow(m: int, hop: int) -> None:
    rng = np.random.default_rng(m + hop)
    x = rng.normal(size=20 * m) + 1j * rng.normal(size=20 * m)
    h = pfb.prototype(m)
    assert np.allclose(pfb.direct(x, h, m, hop), pfb.polyphase(x, h, m, hop), atol=1e-12)


def test_edge_and_isolation() -> None:
    lv = pfb.levels(3.5)
    assert lv[3] == pytest.approx(-7.02, abs=0.05) and lv[4] == pytest.approx(-7.02, abs=0.05)     # -1 dBFS less 6.02
    assert pfb.isolation(step=1 / 4)[0] < -80
