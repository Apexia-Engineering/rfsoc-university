# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Four runs in a row, each with its own samples, judged the way compare.py judges a board."""
import os

import cocotb
import numpy as np

import compare
import regs
import spectrum_model as sm
from tb_lib import Bench

N = int(os.environ["CAP_N"])


@cocotb.test()
async def four_runs_in_a_row(dut):
    """The first run after a reset is the easy one. Ask for more."""
    tb = Bench(dut, N)
    await tb.start()
    assert await tb.read(regs.ID) == regs.ID_VALUE
    for run, k in enumerate((1, 0, 2, 1)):
        rf = sm.NCO + (5.0 + 11 * run) * sm.FS / N                # exactly on a bin, a new one each run
        i, q = sm.simulate([(rf, 0.25)], N << k, seed=run)
        await tb.start_run(k)
        tb.send(i, q)
        assert await tb.wait_done() & regs.STATUS_DONE
        got = await tb.power()
        bad = [text for ok, text in compare.judge(sm.measure(i, q, k, N), np.asarray(got)) if not ok]
        assert not bad, f"run {run + 1}: " + "; ".join(bad)
