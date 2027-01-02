# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Build axis_fir in SystemVerilog, VHDL or both, and run the tests in tb_axis_fir.py on it."""
import os
from pathlib import Path

import pytest
from cocotb_tools.runner import get_runner

LAB = Path(__file__).resolve().parent.parent
SRC = os.environ.get("LAB_SRC", "exercise")
WAVES = os.environ.get("WAVES") == "1"


@pytest.mark.parametrize("hdl", os.environ.get("LAB_HDL", "sv").split(","))
def test_axis_fir(hdl):
    sim, ext = ("icarus", ("v", "sv")) if hdl == "sv" else ("ghdl", ("vhd", "vhd"))
    runner = get_runner(sim)
    build = LAB / "build" / f"{SRC}_{hdl}"
    args = ["--std=08", f"--workdir={build}"] if hdl == "vhdl" else []
    build.mkdir(parents=True, exist_ok=True)
    runner.build(sources=[LAB / f"rtl/fir_dut.{ext[0]}", LAB / SRC / f"axis_fir.{ext[1]}"],
                 hdl_toplevel="axis_fir", build_dir=build, build_args=args, always=True, waves=WAVES,
                 timescale=("1ns", "1ps") if hdl == "sv" else None)
    runner.test(hdl_toplevel="axis_fir", test_module="tb_axis_fir", test_dir=LAB / "tests",
                build_dir=build, test_args=args, results_xml=str(build / "results.xml"), waves=WAVES)
