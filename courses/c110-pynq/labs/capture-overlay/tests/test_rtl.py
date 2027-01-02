# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Build each design and run its cocotb tests: the packetizer in Verilog and in VHDL, the join in Verilog."""
from __future__ import annotations

import os
from pathlib import Path

import pytest
from cocotb_tools.runner import get_runner

LAB = Path(__file__).resolve().parent.parent
RTL = Path(os.environ.get("RTL", LAB / "rtl")).resolve()    # RTL=/other/folder tests another copy


@pytest.mark.parametrize(("sim", "top", "ext", "module"), [
    pytest.param("icarus", "iq_packetizer", "v", "tb_packetizer", id="packetizer-verilog"),
    pytest.param("ghdl", "iq_packetizer", "vhd", "tb_packetizer", id="packetizer-vhdl"),
    pytest.param("icarus", "iq_join", "v", "tb_join", id="join-verilog"),
])
def test_rtl(sim, top, ext, module):
    runner = get_runner(sim)
    build = LAB / "build" / f"{top}-{sim}"
    std = ["--std=08"] if sim == "ghdl" else []
    runner.build(sources=[RTL / f"{top}.{ext}"], hdl_toplevel=top, build_dir=build, always=True,
                 build_args=std, **({} if sim == "ghdl" else {"timescale": ("1ns", "1ps")}))
    runner.test(hdl_toplevel=top, test_module=module, test_dir=LAB / "tests", build_dir=build,
                test_args=[*std, f"--workdir={build}"] if sim == "ghdl" else [],
                results_xml=str(build / "results.xml"))
