# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""cocotb checks on xeng: one product by hand, then whole accumulations against the NumPy model."""
import os

import cocotb
import numpy as np
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

import model

NCH = int(os.environ["NCH"])


async def start(dut, acc_len):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    for s in (dut.in_valid, dut.in_chan0, dut.a_re, dut.a_im, dut.b_re, dut.b_im):
        s.value = 0
    dut.acc_len.value, dut.rst.value = acc_len, 1
    for _ in range(3):
        await FallingEdge(dut.clk)
    dut.rst.value = 0


async def run(dut, a, b, gaps=None, tail=4):
    """Send spectra x channels, and return the dumps as a list of (chan, aa, bb, ab)."""
    out = []
    a, b = a.ravel(), b.ravel()
    k = clocks = 0
    while k < len(a) or tail:
        live = k < len(a) and not (gaps is not None and gaps.random() < 0.3)
        if k >= len(a):
            tail -= 1
        dut.in_valid.value = int(live)
        dut.in_chan0.value = int(live and k % NCH == 0)
        if live:
            dut.a_re.value, dut.a_im.value = int(a[k].real), int(a[k].imag)
            dut.b_re.value, dut.b_im.value = int(b[k].real), int(b[k].imag)
            k += 1
        await FallingEdge(dut.clk)
        clocks += 1
        if dut.out_valid.value == 1:
            out.append((int(dut.out_chan.value), dut.aa.value.to_signed(), dut.bb.value.to_signed(),
                        complex(dut.ab_re.value.to_signed(), dut.ab_im.value.to_signed())))
    return out


def check(out, a, b, acc_len):
    aa, bb, ab = model.accumulate(a, b, acc_len)
    assert len(out) == aa.size, f"{len(out)} outputs, expected {aa.size}: one per channel and accumulation"
    for i, (ch, x, y, z) in enumerate(out):
        d, c = divmod(i, NCH)
        assert ch == c, f"output {i} says channel {ch}"
        where = f"accumulation {d}, channel {c}"
        assert z == ab[d, c], f"{where}: ab is {z}, the model says {ab[d, c]}"
        assert (x, y) == (aa[d, c], bb[d, c]), f"{where}: powers {x} {y}, the model says {aa[d, c]:.0f} {bb[d, c]:.0f}"


def codes(rng, spectra):
    return rng.integers(-7, 8, (spectra, NCH)) + 1j * rng.integers(-7, 8, (spectra, NCH))


@cocotb.test()
async def a_quarter_turn_by_hand(dut):
    """a leads b by 90 degrees: a x conj(b) = 2j x 3 = +6j."""
    await start(dut, 1)
    out = await run(dut, np.full((1, NCH), 2j), np.full((1, NCH), 3 + 0j))
    assert out[0] == (0, 4, 9, 6j), f"got {out[0]}"


@cocotb.test()
async def three_accumulations(dut):
    """The second and third start from zero, and nothing is lost between them."""
    rng = np.random.default_rng(2)
    await start(dut, 5)
    a, b = codes(rng, 15), codes(rng, 15)
    check(await run(dut, a, b), a, b, 5)


@cocotb.test()
async def gaps_in_the_data(dut):
    rng = np.random.default_rng(3)
    await start(dut, 4)
    a, b = codes(rng, 8), codes(rng, 8)
    check(await run(dut, a, b, gaps=np.random.default_rng(4)), a, b, 4)


@cocotb.test()
async def waits_for_channel_0(dut):
    """After reset the block must ignore data until a spectrum starts, even if more than a whole one goes by."""
    rng = np.random.default_rng(5)
    await start(dut, 2)
    for _ in range(NCH + 3):
        dut.in_valid.value, dut.in_chan0.value, dut.a_re.value, dut.b_re.value = 1, 0, 7, 7
        await FallingEdge(dut.clk)
    a, b = codes(rng, 2), codes(rng, 2)
    check(await run(dut, a, b), a, b, 2)


@cocotb.test()
async def the_largest_sum(dut):
    """Every sample at -7 - 7j: the sums grow as fast as they can, and must not wrap early."""
    await start(dut, 40)
    a = np.full((40, NCH), -7 - 7j)
    out = await run(dut, a, a)
    assert out[0][1:] == (40 * 98, 40 * 98, 40 * 98 + 0j)
