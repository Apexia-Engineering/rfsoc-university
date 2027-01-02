# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The board top level, with stand-ins for AMD's IBUFDS and BUFG.

It keeps the real 100 MHz setting, so nothing blinks in the time simulated here. What these
tests prove is the wiring: the differential clock reaches the counter, the button's polarity
is right, and a dead clock input really does stop everything but led(3).
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import Timer

LAB = Path(__file__).resolve().parent.parent
TESTS = Path(__file__).resolve().parent


async def differential_clock(dut) -> None:
    while True:
        dut.sys_clk_p.value, dut.sys_clk_n.value = 1, 0
        await Timer(5, unit="ns")
        dut.sys_clk_p.value, dut.sys_clk_n.value = 0, 1
        await Timer(5, unit="ns")


def bits(dut) -> str:
    return str(dut.led.value)


@cocotb.test()
async def clock_and_button_reach_the_core(dut):
    dut.urst_n.value = 1
    cocotb.start_soon(differential_clock(dut))
    await Timer(52, unit="ns")
    assert bits(dut) == "1010", f"button up: expected 1010, got {bits(dut)}"
    dut.urst_n.value = 0
    await Timer(50, unit="ns")
    assert bits(dut) == "1110", f"button down: expected 1110, got {bits(dut)}"
    dut.urst_n.value = 1
    await Timer(50, unit="ns")
    assert bits(dut) == "1010", f"button up again: expected 1010, got {bits(dut)}"


@cocotb.test()
async def a_dead_clock_leaves_only_led3_honest(dut):
    """Both clock wires stuck low, as an AC-coupled input with no bias might sit."""
    dut.urst_n.value = 1
    dut.sys_clk_p.value, dut.sys_clk_n.value = 0, 0
    await Timer(50, unit="ns")
    before = bits(dut)
    dut.urst_n.value = 0
    await Timer(200, unit="ns")
    assert bits(dut) == before, "the button changed an LED with no clock running"
    assert bits(dut)[0] == "1", "led(3) needs no clock"


def test_vhdl_top() -> None:
    from cocotb_tools.runner import get_runner

    lib = LAB / "build" / "unisim"
    lib.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [os.environ.get("GHDL", "ghdl"), "-a", "--std=08", "--work=unisim", f"--workdir={lib}", str(TESTS / "unisim_stub.vhd")],
        check=True,
    )
    runner, build_dir = get_runner("ghdl"), LAB / "build" / "top-ghdl"
    flags = ["--std=08", f"-P{lib}"]
    runner.build(
        sources=[LAB / "rtl" / "blinky.vhd", LAB / "rtl" / "blinky_4x2.vhd"],
        hdl_toplevel="blinky_4x2", build_dir=build_dir, build_args=flags, always=True,
    )
    runner.test(
        hdl_toplevel="blinky_4x2", test_module="test_board_top", test_dir=TESTS, build_dir=build_dir,
        test_args=[*flags, f"--workdir={build_dir}"], results_xml=str(build_dir / "results.xml"),
    )


def test_systemverilog_top() -> None:
    from cocotb_tools.runner import get_runner

    runner, build_dir = get_runner("icarus"), LAB / "build" / "top-icarus"
    runner.build(
        sources=[TESTS / "unisim_stub.sv", LAB / "rtl" / "blinky.sv", LAB / "rtl" / "blinky_4x2.sv"],
        hdl_toplevel="blinky_4x2", build_dir=build_dir, timescale=("1ns", "1ps"), always=True,
    )
    runner.test(
        hdl_toplevel="blinky_4x2", test_module="test_board_top", test_dir=TESTS, build_dir=build_dir,
        results_xml=str(build_dir / "results.xml"),
    )
