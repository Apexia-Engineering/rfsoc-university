# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F6 module 3: every design must pass twice, as RTL and as the gates built from it."""
from pathlib import Path

import pytest

import f6lab

LAB = Path(__file__).resolve().parent.parent
CASES = [("grab", "grab_holds_the_first_value"), ("delay2", "delay2_is_two_clocks")]


@pytest.mark.parametrize("top, case", CASES)
def test_rtl(top, case):
    f6lab.run(LAB, [top], top, "cocotb_gate_sim", testcase=case)


@pytest.mark.parametrize("top, case", CASES)
def test_gates(top, case):
    out = f6lab.build_root(LAB, top) / "synth"
    f6lab.synth([f6lab.source(LAB, top)], top, out, verilog_out=True)
    f6lab.run_gates(LAB, out / f"{top}_netlist.v", top, "cocotb_gate_sim", testcase=case)
