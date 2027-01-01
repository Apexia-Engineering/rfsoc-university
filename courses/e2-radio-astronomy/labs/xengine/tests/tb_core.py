# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""cocotb check of the whole core: correlated noise in, a correlation coefficient and a phase out."""
import os

import cocotb
import numpy as np
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

import model

NCH = int(os.environ["NCH"])


@cocotb.test()
async def measures_a_known_correlation(dut):
    rng = np.random.default_rng(7)
    spectra, rho, phase, rms = 600, 0.3, 0.7, 2000.0
    a, b = model.noise(rng, spectra, NCH, rho, phase, rms)
    coef = round(2.83 / rms * 2 ** 16)
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.in_valid.value = 0
    dut.acc_len.value, dut.coef_a.value, dut.coef_b.value, dut.rst.value = spectra, coef, coef, 1
    for _ in range(3):
        await FallingEdge(dut.clk)
    dut.rst.value = 0
    out = []
    flat_a, flat_b = a.ravel(), b.ravel()
    for k in range(len(flat_a) + 6):
        live = k < len(flat_a)
        dut.in_valid.value = int(live)
        dut.in_chan0.value = int(live and k % NCH == 0)
        if live:
            dut.a_re.value, dut.a_im.value = int(flat_a[k].real), int(flat_a[k].imag)
            dut.b_re.value, dut.b_im.value = int(flat_b[k].real), int(flat_b[k].imag)
        await FallingEdge(dut.clk)
        if dut.out_valid.value == 1:
            out.append((dut.aa.value.to_signed(), dut.bb.value.to_signed(),
                        complex(dut.ab_re.value.to_signed(), dut.ab_im.value.to_signed())))
    (qa, ca), (qb, cb) = model.requant(a, coef), model.requant(b, coef)
    aa, bb, ab = model.accumulate(qa, qb, spectra)
    assert [o[0] for o in out] == list(aa[0]) and [o[2] for o in out] == list(ab[0]), "the core and the model differ"
    assert (int(dut.clips_a.value), int(dut.clips_b.value)) == (ca.sum(), cb.sum()), "clip counters"
    v = sum(o[2] for o in out) / np.sqrt(sum(o[0] for o in out) * sum(o[1] for o in out))
    noise = 1 / np.sqrt(spectra * NCH)
    dut._log.info(f"correlation {abs(v):.3f} at {np.degrees(np.angle(v)):.1f} deg")
    assert abs(abs(v) - rho) < 4 * noise and abs(np.angle(v) - phase) < 4 * noise / rho
