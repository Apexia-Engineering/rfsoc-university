# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""cocotb check on chan_align: load four channels one by one, commit once, compare every bit."""
import sys
from pathlib import Path

import cocotb
import numpy as np
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB.parent / "frac-delay"), str(LAB.parent)]
import fd  # noqa: E402

N_CH = 4
MASK = 0xFFFF


def pack(values):
    return sum((int(v) & MASK) << (16 * i) for i, v in enumerate(values))


def unpack(word):
    out = [(word >> (16 * i)) & MASK for i in range(N_CH)]
    return [v - 65536 if v > 32767 else v for v in out]


@cocotb.test()
async def four_channels_match_the_model(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    for s in (dut.load, dut.load_shift, dut.load_ch, dut.load_addr, dut.load_re, dut.load_im, dut.shift,
              dut.commit, dut.in_valid, dut.in_re, dut.in_im):
        s.value = 0
    dut.rst.value = 1
    for _ in range(3):
        await FallingEdge(dut.clk)
    dut.rst.value = 0

    shifts = [0, 3, 15, 1]
    taps = [fd.quantize(fd.fit_taps(lambda nu, d=d, p=p: np.exp(1j * p - 2j * np.pi * nu * d), 16, 0.33))
            for d, p in ((0.0, 0.0), (0.31, 1.0), (-0.45, -2.5), (0.12, 3.0))]
    for i in range(N_CH):
        dut.load_ch.value = i
        dut.load_shift.value, dut.shift.value = 1, shifts[i]
        await FallingEdge(dut.clk)
        dut.load_shift.value = 0
        for k in range(16):
            dut.load.value, dut.load_addr.value = 1, k
            dut.load_re.value, dut.load_im.value = int(taps[i][0][k]), int(taps[i][1][k])
            await FallingEdge(dut.clk)
        dut.load.value = 0
    dut.commit.value = 1
    await FallingEdge(dut.clk)
    dut.commit.value = 0

    n = 90
    rng = np.random.default_rng(1)
    xi, xq = rng.integers(-32768, 32767, (2, N_CH, n))
    got, i = [], 0
    for _ in range(4 * n):
        send = i < n and rng.random() < 0.7
        dut.in_valid.value = int(send)
        if send:
            dut.in_re.value, dut.in_im.value = pack(xi[:, i]), pack(xq[:, i])
            i += 1
        await FallingEdge(dut.clk)
        if dut.out_valid.value == 1:
            got.append((unpack(int(dut.out_re.value)), unpack(int(dut.out_im.value))))
        if len(got) == n:
            break
    got = np.array(got)                                       # (samples, re/im, channels)
    assert len(got) == n
    for ch in range(N_CH):
        s = shifts[ch]
        late = [np.concatenate([np.zeros(s, dtype=int), v[ch]])[:n] for v in (xi, xq)]
        want = np.array(fd.cfir(*late, *taps[ch]))
        assert np.array_equal(got[:, :, ch].T, want), f"channel {ch} differs from the model"
