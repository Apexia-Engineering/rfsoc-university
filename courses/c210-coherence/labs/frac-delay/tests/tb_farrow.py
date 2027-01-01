# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""cocotb checks on the Farrow filter: bit for bit the Python model, with mu fixed and moving."""
import sys
from pathlib import Path

import cocotb
import numpy as np
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fd  # noqa: E402


async def start(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.in_valid.value, dut.in_x.value, dut.in_mu.value, dut.rst.value = 0, 0, 0, 1
    for _ in range(3):
        await FallingEdge(dut.clk)
    dut.rst.value = 0


async def stream(dut, x, mu, gaps=False):
    rng = np.random.default_rng(5)
    out, i = [], 0
    for _ in range(4 * len(x) + 80):
        send = i < len(x) and not (gaps and rng.random() < 0.4)
        dut.in_valid.value = int(send)
        # garbage on idle cycles: a design that ignores in_valid picks it up
        dut.in_x.value = int(x[i]) if send else int(rng.integers(-32768, 32767))
        dut.in_mu.value = int(mu[i]) if send else int(rng.integers(-32768, 32767))
        i += send
        await FallingEdge(dut.clk)
        if dut.out_valid.value == 1:
            out.append(dut.out_y.value.to_signed())
        if len(out) == len(x):
            break
    assert len(out) == len(x), f"{len(out)} outputs for {len(x)} inputs"
    return np.array(out)


@cocotb.test()
async def fixed_mu(dut):
    await start(dut)
    rng = np.random.default_rng(1)
    for mu in (0, 21845, -32768):
        x = rng.integers(-20000, 20000, 60)
        x[:12] = 0                               # let the previous run drain
        got = await stream(dut, x, np.full(60, mu))
        want = fd.farrow(x, mu, fd.FARROW_COEFS)
        assert np.array_equal(got[12:], want[12:]), f"mu = {mu}: wrong from sample {12 + np.argmax(got[12:] != want[12:])}"


@cocotb.test()
async def mu_changes_every_sample(dut):
    await start(dut)
    rng = np.random.default_rng(2)
    x, mu = rng.integers(-32768, 32767, 200), rng.integers(-32768, 32767, 200)
    got = await stream(dut, x, mu, gaps=True)
    want = fd.farrow(x, mu, fd.FARROW_COEFS)
    assert np.array_equal(got, want), "mu or a branch is used with the wrong sample's partner"
