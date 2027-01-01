# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""230 module 3: the FFT in pieces equals NumPy's, and the corner turn puts every bin in its place."""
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
import ssr_fft  # noqa: E402

L, M = int(os.environ.get("C230_L", "4")), int(os.environ.get("C230_M", "8"))


@cocotb.test()
async def bins_in_order(dut):
    """Six frames: three back to back, then three with gaps. Each word carries its frame and bin number."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    rng, frames = random.Random(230), 6
    dut.rst.value = 1
    dut.in_valid.value = 0
    for _ in range(4):
        await FallingEdge(dut.clk)
    dut.rst.value = 0
    words = [[(f << 16) | int(b) for b in row] for f in range(frames) for row in ssr_fft.output_order(L * M, L)]
    sent, out, clock, ended = 0, [], 0, []
    while len(out) < frames * M and clock < 20 * frames * M:
        go = sent < len(words) and (sent < 3 * M or rng.random() < 0.6)
        dut.in_valid.value = int(go)
        dut.d.value = c230lab.pack(words[sent], 32) if go else 0
        sent += go
        if go and sent % M == 0:
            ended.append(clock)
        await FallingEdge(dut.clk)
        clock += 1
        if int(dut.out_valid.value):
            f, t = divmod(len(out), M)
            assert int(dut.out_first.value) == (t == 0), f"frame {f}, clock {t}: out_first is {int(dut.out_first.value)}"
            if t == 0:
                assert clock - ended[f] == 3, f"frame {f} started {clock - ended[f]} clocks after its last word, expected 3"
            assert dut.q.value.is_resolvable, (f"frame {f}, clock {t}: the output is X: some addresses were never written, "
                                               "so others were written more than once")
            got = c230lab.unpack(int(dut.q.value), L, 32, signed=False)
            want = [(f << 16) | (t * L + k) for k in range(L)]
            assert got == want, (f"frame {f}, clock {t}: lanes hold bins {[g & 0xffff for g in got]}, "
                                 f"expected {[w & 0xffff for w in want]}")
            out.append(got)
    assert len(out) == frames * M, f"{len(out)} words out for {frames * M} in"


@pytest.mark.parametrize("lanes,m", [(4, 8), (8, 32)])
def test_corner_turn(lanes: int, m: int) -> None:
    c230lab.run(__file__, ["corner_turn"], "corner_turn", "test_wideband", parameters={"L": lanes, "M": m},
                tag=f"corner-{lanes}-{m}", extra_env={"C230_L": str(lanes), "C230_M": str(m)})


@pytest.mark.parametrize("duty,spectra,percent", [(1.0, 12000, 0.913), (0.05, 600, 4.082)])
def test_scatter_follows_the_radiometer_equation(duty: float, spectra: int, percent: float) -> None:
    s, scatter, k = ssr_fft.spectrometer(0.020, duty)
    assert k == spectra and 100 * scatter == pytest.approx(percent, abs=0.001)
    assert np.delete(s, 1000).std() == pytest.approx(scatter, rel=0.05)     # what the data does, not the formula


@pytest.mark.parametrize("n,lanes", [(32, 4), (1024, 8), (4096, 16)])
def test_fft_in_pieces(n: int, lanes: int) -> None:
    rng = np.random.default_rng(n)
    x = rng.normal(size=n) + 1j * rng.normal(size=n)
    assert np.allclose(ssr_fft.wideband_fft(x, lanes), np.fft.fft(x)[ssr_fft.output_order(n, lanes)], atol=1e-10)
