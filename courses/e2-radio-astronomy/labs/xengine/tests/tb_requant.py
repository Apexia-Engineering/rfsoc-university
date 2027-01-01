# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""cocotb checks on requant: rounding, limits and the clip flag, against the NumPy model."""
import cocotb
import numpy as np
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

import model


async def start(dut, coef):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    for s in (dut.in_valid, dut.in_chan0, dut.in_re, dut.in_im):
        s.value = 0
    dut.coef.value, dut.rst.value = coef, 1
    for _ in range(3):
        await FallingEdge(dut.clk)
    dut.rst.value = 0


async def run(dut, x):
    """Send samples on every clock and collect (re, im, clip, chan0) two clocks later."""
    out = []
    for i in range(len(x) + 2):
        live = i < len(x)
        dut.in_valid.value = int(live)
        dut.in_chan0.value = int(live and i % 5 == 0)
        dut.in_re.value = int(x[i].real) if live else 0
        dut.in_im.value = int(x[i].imag) if live else 0
        await FallingEdge(dut.clk)
        if dut.out_valid.value == 1:
            out.append((dut.q_re.value.to_signed(), dut.q_im.value.to_signed(), int(dut.clip.value), int(dut.out_chan0.value)))
    return out


@cocotb.test()
async def every_rounding_case(dut):
    """A gain of 1/16 makes every sixteenth visible, halves included."""
    await start(dut, 2 ** 12)
    x = np.arange(-160, 161) + 1j * np.arange(160, -161, -1)
    want, clip = model.requant(x, 2 ** 12)
    got = await run(dut, x)
    assert len(got) == len(x), "one output for every input"
    for k, (re, im, c, c0) in enumerate(got):
        assert re == want[k].real and im == want[k].imag, \
            f"{x[k].real / 16:+.4f} {x[k].imag / 16:+.4f} gave {re} {im}, the model says {want[k].real:.0f} {want[k].imag:.0f}"
        assert c == clip[k], f"clip flag wrong at {x[k] / 16}"
        assert c0 == int(k % 5 == 0), "chan0 must travel with its sample"


@cocotb.test()
async def loud_noise_has_no_offset(dut):
    """Half of these samples are out of range. With equal limits on both sides the mean stays near 0."""
    await start(dut, 200)
    rng = np.random.default_rng(1)
    x = np.round(2000 * (rng.standard_normal(4000) + 1j * rng.standard_normal(4000)))
    want, _ = model.requant(x, 200)
    got = np.array([(r, i) for r, i, _, _ in await run(dut, x)])
    assert np.array_equal(got[:, 0], want.real) and np.array_equal(got[:, 1], want.imag)
    assert got.min() == -7 and got.max() == 7, "the codes run from -7 to 7: -8 is never used"
