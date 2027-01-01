# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""cocotb test for iq_join: I in the low half, Q in the high half, both copies the same."""
from __future__ import annotations

import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge


@cocotb.test()
async def i_low_q_high(dut):
    rng = random.Random(2)
    for s in (dut.s_axis_i_tdata, dut.s_axis_q_tdata, dut.s_axis_i_tvalid, dut.s_axis_q_tvalid,
              dut.m0_axis_tready, dut.m1_axis_tready, dut.aresetn):
        s.value = 0
    cocotb.start_soon(Clock(dut.aclk, 3256, unit="ps").start())
    for _ in range(3):
        await FallingEdge(dut.aclk)
    dut.aresetn.value = 1
    want = None
    for _ in range(400):
        i, q, vi, vq = rng.getrandbits(16), rng.getrandbits(16), rng.random() < 0.9, rng.random() < 0.9
        dut.s_axis_i_tdata.value, dut.s_axis_q_tdata.value = i, q
        dut.s_axis_i_tvalid.value, dut.s_axis_q_tvalid.value = int(vi), int(vq)
        dut.m0_axis_tready.value = rng.getrandbits(1)       # must make no difference
        await FallingEdge(dut.aclk)
        want = (q << 16 | i) if vi and vq else None
        for data, valid in ((dut.m0_axis_tdata, dut.m0_axis_tvalid), (dut.m1_axis_tdata, dut.m1_axis_tvalid)):
            assert int(valid.value) == (want is not None)
            if want is not None:
                assert int(data.value) == want
        assert int(dut.s_axis_i_tready.value) == int(dut.s_axis_q_tready.value) == 1
