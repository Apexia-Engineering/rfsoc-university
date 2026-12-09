# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Your first cocotb test: drive every pair of inputs into adder and check the sum.

    pytest -q tests        builds adder with GHDL and with Icarus Verilog, runs the test on each
"""
from __future__ import annotations

from pathlib import Path

import cocotb
import pytest
from cocotb.triggers import Timer

LAB = Path(__file__).resolve().parent.parent


@cocotb.test()
async def adds_every_pair(dut):
    """All 256 input pairs give a + b on the 5-bit output."""
    for a in range(16):
        for b in range(16):
            dut.a.value = a
            dut.b.value = b
            await Timer(1, unit="ns")  # let the new inputs settle through the logic
            assert int(dut.sum.value) == a + b, f"{a} + {b} gave {int(dut.sum.value)}"


# ---------------------------------------------------------------- pytest runner
CASES = [
    pytest.param("ghdl", LAB / "rtl" / "adder.vhd", id="vhdl-ghdl"),
    pytest.param("icarus", LAB / "rtl" / "adder.v", id="verilog-icarus"),
]


@pytest.mark.parametrize(("sim", "source"), CASES)
def test_adder(sim: str, source: Path) -> None:
    from cocotb_tools.runner import get_runner

    runner = get_runner(sim)
    build_dir = LAB / "build" / sim
    test_args = ["--std=08", f"--workdir={build_dir}"] if sim == "ghdl" else []
    runner.build(
        sources=[source],
        hdl_toplevel="adder",
        build_dir=build_dir,
        build_args=["--std=08"] if sim == "ghdl" else [],
        always=True,
    )
    runner.test(
        hdl_toplevel="adder",
        test_module="test_adder",
        test_dir=Path(__file__).resolve().parent,
        build_dir=build_dir,
        test_args=test_args,
        results_xml=str(build_dir / "results.xml"),
    )
