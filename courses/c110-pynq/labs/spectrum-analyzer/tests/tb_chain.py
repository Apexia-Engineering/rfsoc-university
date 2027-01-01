# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A tone above the NCO must come out above it, and every bit must match the golden model."""
import os

import cocotb
import numpy as np
import regs
import spectrum_model as model
from tb_lib import Bench

N, SWAP = int(os.environ["CHAIN_N"]), int(os.environ["CHAIN_SWAP"])


@cocotb.test()
async def a_positive_tone_lands_in_a_positive_bin(dut):
    b = Bench(dut, N)
    await b.start()
    rng, frames, bin_ = np.random.default_rng(5), 4, 5
    t = np.arange(N * frames)
    z = 9000 * np.exp(2j * np.pi * (bin_ * t / N + 0.1)) + 40 * (rng.normal(size=len(t)) + 1j * rng.normal(size=len(t)))
    i, q = np.round(z.real).astype(int), np.round(z.imag).astype(int)
    await b.start_run(2)                        # armed first, so the run starts at the first sample
    b.idle = 0                                  # the converter never stops
    b.send(i, q)
    status = await b.wait_done()
    got = await b.power()
    want = model.measure(q if SWAP else i, i if SWAP else q, 2, n=N)
    assert np.array_equal(got, want), "not the golden model's numbers"
    assert await b.read(regs.PEAK_BIN) == ((N - bin_) if SWAP else bin_)
    assert not status & regs.STATUS_GAP, "the join left a hole in the stream"
