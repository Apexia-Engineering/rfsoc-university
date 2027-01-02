# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""cocotb tests for counter, run against both the VHDL and the Verilog source.

    pytest -q tests        builds with GHDL and with Icarus Verilog, runs every test on each
"""
from __future__ import annotations

from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, ReadOnly, RisingEdge

LAB = Path(__file__).resolve().parent.parent
WIDTH = 4


async def reset(dut) -> None:
    """Start the clock and hold reset for two edges."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.rst.value = 1
    dut.en.value = 0
    await ClockCycles(dut.clk, 2)
    dut.rst.value = 0
    await RisingEdge(dut.clk)


@cocotb.test()
async def counts_and_wraps(dut):
    """Counts up by one per enabled clock and wraps from all ones to zero."""
    await reset(dut)
    width = len(dut.count)
    await ReadOnly()
    assert int(dut.count.value) == 0, "count should be 0 after reset"
    await RisingEdge(dut.clk)
    dut.en.value = 1
    for i in range(1, 2**width + 3):
        await RisingEdge(dut.clk)
        await ReadOnly()
        assert int(dut.count.value) == i % 2**width, f"step {i}"


@cocotb.test()
async def holds_when_disabled(dut):
    """Holds its value while en is low and clears on reset."""
    await reset(dut)
    dut.en.value = 1
    await ClockCycles(dut.clk, 5)
    dut.en.value = 0
    await RisingEdge(dut.clk)
    await ReadOnly()
    held = int(dut.count.value)
    await ClockCycles(dut.clk, 3)
    await ReadOnly()
    assert int(dut.count.value) == held, "count changed while en = 0"
    await RisingEdge(dut.clk)
    dut.rst.value = 1
    dut.en.value = 1  # reset must win over enable
    await RisingEdge(dut.clk)
    await ReadOnly()
    assert int(dut.count.value) == 0, "reset did not clear count"


# ---------------------------------------------------------------- pytest runner
CASES = [
    pytest.param("ghdl", LAB / "rtl" / "counter.vhd", id="vhdl-ghdl"),
    pytest.param("icarus", LAB / "rtl" / "counter.v", id="verilog-icarus"),
]


@pytest.mark.parametrize(("sim", "source"), CASES)
def test_counter(sim: str, source: Path) -> None:
    from cocotb_tools.runner import get_runner

    runner = get_runner(sim)
    build_dir = LAB / "build" / sim
    if sim == "ghdl":
        build_args = ["--std=08"]
        test_args = ["--std=08", f"--workdir={build_dir}"]
        extra = {}
    else:
        build_args, test_args = [], []
        extra = {"timescale": ("1ns", "1ps")}
    runner.build(
        sources=[source],
        hdl_toplevel="counter",
        build_dir=build_dir,
        build_args=build_args,
        parameters={"WIDTH": WIDTH},
        always=True,
        **extra,
    )
    runner.test(
        hdl_toplevel="counter",
        test_module="test_counter",
        test_dir=Path(__file__).resolve().parent,
        build_dir=build_dir,
        test_args=test_args,
        parameters={"WIDTH": WIDTH},
        results_xml=str(build_dir / "results.xml"),
    )
    # cocotb reads WAVES=1 from the environment itself: Icarus then writes
    # build/icarus/counter.fst and GHDL writes tests/counter.ghw.
