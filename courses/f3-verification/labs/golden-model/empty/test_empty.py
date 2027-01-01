# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Three tests that pass whatever the design does. Run them with `make empty`.

Each one is a real slip, and each one leaves the same fingerprint in the summary table.
"""
import cocotb
import numpy as np
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, RisingEdge


async def drive_and_check(dut, x):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.rst.value = 0
    dut.gain.value = 16384
    for sample in x:
        dut.in_data.value, dut.in_valid.value = int(sample), 1
        await RisingEdge(dut.clk)
    await ClockCycles(dut.clk, 2)
    assert False, "if this line runs, the test fails: that is how you know whether it ran"


@cocotb.test()
async def started_but_not_awaited(dut):
    """start_soon() starts a task and carries on. The test ends before the task has done anything."""
    cocotb.start_soon(drive_and_check(dut, [1, 2, 3]))


@cocotb.test()
async def no_vectors(dut):
    """The vectors came from a filter that matched none of them, so the loop has nothing to do."""
    x = np.arange(1000)
    for sample in x[x > 32767]:
        dut.in_data.value = int(sample)
        await RisingEdge(dut.clk)
        assert dut.out_data.value.to_signed() == sample


@cocotb.test()
async def checker_never_fires(dut):
    """Time passes, but the check waits for a signal that never comes, and nobody counts."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.rst.value = 1                          # the slip: reset is never released

    async def check():
        while True:
            await RisingEdge(dut.clk)
            if dut.out_valid.value == 1:
                assert False, "never reached"

    cocotb.start_soon(check())
    dut.in_valid.value = 1
    await ClockCycles(dut.clk, 100)
