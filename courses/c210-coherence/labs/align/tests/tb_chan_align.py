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


async def load(dut, shifts, taps, commit=True):
    """Fill every channel's standby bank, one tap per clock, and commit once at the end."""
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
    if commit:
        dut.commit.value = 1
        await FallingEdge(dut.clk)
        dut.commit.value = 0


async def stream(dut, xi, xq, rng):
    """Send the samples with random gaps. Returns the outputs: (samples, re/im, channels)."""
    n, got, i = xi.shape[1], [], 0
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
    dut.in_valid.value = 0
    assert len(got) == n
    return np.array(got)


def model(xi, xq, shifts, taps):
    """The same as stream(), from the Python model."""
    out = []
    for ch in range(N_CH):
        s = shifts[ch]
        late = [np.concatenate([np.zeros(s, dtype=int), v[ch]])[: xi.shape[1]] for v in (xi, xq)]
        out.append(fd.cfir(*late, *taps[ch]))
    return np.array(out).transpose(2, 1, 0)


def design(delays, phases):
    return [fd.quantize(fd.fit_taps(lambda nu, d=d, p=p: np.exp(1j * p - 2j * np.pi * nu * d), 16, 0.33))
            for d, p in zip(delays, phases)]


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

    n = 90
    rng = np.random.default_rng(1)
    xi, xq = rng.integers(-32768, 32767, (2, N_CH, 3 * n))

    shifts, taps = [0, 3, 15, 1], design((0.0, 0.31, -0.45, 0.12), (0.0, 1.0, -2.5, 3.0))
    await load(dut, shifts, taps)
    got = await stream(dut, xi[:, :n], xq[:, :n], rng)
    want = model(xi, xq, shifts, taps)
    for ch in range(N_CH):
        assert np.array_equal(got[:, :, ch], want[:n, :, ch]), f"channel {ch} differs from the model"

    # new settings wait in the standby registers: nothing may change before the commit
    shifts2, taps2 = [4, 0, 2, 9], design((-0.2, 0.4, 0.05, -0.33), (1.0, 0.0, 2.0, -1.0))
    await load(dut, shifts2, taps2, commit=False)
    got = await stream(dut, xi[:, n:2 * n], xq[:, n:2 * n], rng)
    assert np.array_equal(got, want[n:2 * n]), "a loaded shift or tap was used before the commit"

    # one commit, then 32 outputs that may mix old and new, then every channel follows the new model
    await load(dut, shifts2, taps2)
    got = await stream(dut, xi[:, 2 * n:], xq[:, 2 * n:], rng)
    want = model(xi, xq, shifts2, taps2)
    assert np.array_equal(got[32:], want[2 * n + 32:]), "after a commit and 32 samples the new settings must hold"
