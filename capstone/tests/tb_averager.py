# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The averager alone at its limit: 2^16 frames of the largest power the FFT can send."""
import os

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge, with_timeout

N = int(os.environ["CAP_N"])
LARGEST = 2 * (2**23) ** 2                  # both parts at the end of their 24 bits: 2^47


@cocotb.test()
async def sixty_five_thousand_frames(dut):
    for name in ("run_start", "in_valid", "in_sof", "rd_bin", "busy"):
        getattr(dut, name).value = 0
    dut.rst.value = 1
    dut.run_log2.value = 16
    dut.in_power.value = LARGEST
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    for _ in range(3):
        await FallingEdge(dut.clk)
    dut.rst.value = 0
    dut.busy.value = 1
    await FallingEdge(dut.clk)
    dut.in_valid.value = 1
    dut.in_sof.value = 1
    await FallingEdge(dut.clk)
    dut.in_sof.value = 0
    clocks = N * 2**16                      # half a million, with no Python in them
    await with_timeout(RisingEdge(dut.run_done), 10 * (clocks + 100), "ns")
    await FallingEdge(dut.clk)
    dut.in_valid.value = 0
    dut.busy.value = 0
    assert int(dut.frames.value) == 65536
    assert int(dut.peak_bin.value) == 0, "every bin is equal, so the lowest one wins"
    for k in range(N):
        dut.rd_bin.value = k
        for _ in range(3):
            await FallingEdge(dut.clk)
        assert int(dut.rd_data.value) == LARGEST << 16, f"bin {k}"
