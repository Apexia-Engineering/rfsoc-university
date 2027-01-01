# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 6: fft_sdf against fft_model.py, and fft_model.py against NumPy."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import cocotb
import numpy as np
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

import f4lab

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fft_model as fm  # noqa: E402
import floor  # noqa: E402

N_LOG2 = int(os.environ.get("N_LOG2", "4"))
N = 2**N_LOG2
LATENCY = N - 1 + 3 * N_LOG2


async def transform(dut, re: np.ndarray, im: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Stream frames back to back. Returns the outputs in the order they came, one row per frame."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.start_i.value = 0
    dut.re_i.value = 0
    dut.im_i.value = 0
    for _ in range(3 * N):
        await FallingEdge(dut.clk)
    frames = len(re)
    flat = [(int(a), int(b)) for a, b in zip(re.reshape(-1), im.reshape(-1))]
    got, first = [], None
    for i, (a, b) in enumerate([*flat, *[(0, 0)] * (LATENCY + N)]):
        dut.re_i.value, dut.im_i.value = a, b
        dut.start_i.value = int(i % N == 0 and i < len(flat))
        await FallingEdge(dut.clk)
        if first is None and int(dut.start_o.value):
            first = i
        if first is not None and len(got) < len(flat):
            got.append((dut.re_o.value.to_signed(), dut.im_o.value.to_signed()))
    assert first is not None, "start_o never went high"
    assert first + 1 == LATENCY, f"the first output came {first + 1} clocks after the first input, expected {LATENCY}"
    out = np.array(got).reshape(frames, N, 2)
    return out[..., 0], out[..., 1]


def compare(got, want, what: str) -> None:
    for g, w, part in zip(got, want, ("real", "imaginary")):
        bad = np.argwhere(g != w)
        if len(bad):
            f, i = bad[0]
            raise AssertionError(f"{what}: frame {f}, output {i} (bin {fm.bit_reverse(N)[i]}), {part} part is {g[f, i]}, the model says {w[f, i]}")


@cocotb.test()
async def impulse(dut):
    """An impulse at sample 0 has a flat spectrum: every bin is its height over N."""
    re = np.zeros((1, N), dtype=int)
    re[0, 0] = 16384
    got = await transform(dut, re, np.zeros_like(re))
    assert set(got[0][0].tolist()) == {16384 // N} and not got[1].any(), f"real parts {got[0][0].tolist()}"


@cocotb.test()
async def one_tone_one_bin(dut):
    """A complex tone at bin 3 must come out at position bit_reverse(3) and nowhere else."""
    t = np.arange(N)
    z = np.rint(30000 * np.exp(2j * np.pi * 3 * t / N))
    re, im = await transform(dut, z.real.astype(int)[None], z.imag.astype(int)[None])
    mag = np.abs(re[0] + 1j * im[0])
    where = int(np.argmax(mag))
    assert fm.bit_reverse(N)[where] == 3, f"the peak came out at position {where}, which is bin {fm.bit_reverse(N)[where]}"
    assert abs(mag[where] - 30000) < 4 and np.delete(mag, where).max() < 4


@cocotb.test()
async def frames_back_to_back(dut):
    """Random frames from quiet to full scale with no gap between them, bit for bit."""
    rng = np.random.default_rng(9)
    top = np.array([40, 2000, 23000, 32768, 32768])[:, None]
    re, im = (np.clip(rng.integers(-top, top, (5, N)), -32768, 32767) for _ in range(2))
    re[4], im[4] = np.where(rng.random(N) < 0.5, 32767, -32768), np.where(rng.random(N) < 0.5, 32767, -32768)
    compare(await transform(dut, re, im), fm.fft_fixed(re, im), "random frames")


def test_model_agrees_with_numpy() -> None:
    for n in (16, 64, 1024):
        assert fm.snr_db(n) == pytest.approx({16: 73.0, 64: 66.8, 1024: 54.6}[n], abs=0.5)


def test_noise_per_bin_does_not_depend_on_length() -> None:
    assert fm.noise_lsb2(64) == pytest.approx(fm.noise_lsb2(1024, frames=30), rel=0.1)


def test_floor_of_a_quiet_signal() -> None:
    """16 bits inside are too few for 4096 points: rounding loses the floor, truncation props it up."""
    want = floor.input_floor(4096)
    assert want == pytest.approx(-96.6, abs=0.1)
    even, cut, wide = (floor.measure(4096, *c[1:]) for c in floor.CASES[:3])
    assert even["floor"] < want - 10 and even["zeros"] > 0.9
    assert cut["floor"] > want + 10
    assert wide["floor"] == pytest.approx(want, abs=0.5) and wide["weak"] == pytest.approx(-89.5, abs=1)
    assert floor.expected_floor(4096, 74.0, False) == pytest.approx(-105.4, abs=0.1)


@pytest.mark.parametrize("hdl", f4lab.hdls())
@pytest.mark.parametrize("n_log2", [4, 6])
def test_fft_sdf(hdl, n_log2) -> None:
    f4lab.run(__file__, hdl, ["fft_pkg", "sdf_stage", "fft_sdf"], "fft_sdf", "test_fft",
              parameters={"N_LOG2": n_log2}, tag=f"n{n_log2}", extra_env={"N_LOG2": str(n_log2)})
