# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F6 module 2: the constraints file must be clean, and the checker must earn its keep."""
import os
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))

import xdc  # noqa: E402
import xdc_lint  # noqa: E402

EXPECT = {"clk200_p": 200.0}
PORTS = xdc_lint.ports(LAB / "rtl" / "heartbeat_top.vhd")
GOOD = (LAB / "solution" / "heartbeat_top.xdc").read_text()


def mine() -> Path:
    folder = "constraints" if os.environ.get("F6_SRC", "rtl") == "rtl" else "solution"
    return LAB / folder / "heartbeat_top.xdc"


def test_your_constraints_are_clean():
    found = xdc_lint.lint(PORTS, xdc.read(mine()), EXPECT)
    assert not found, "\n" + "\n".join(found)


def test_both_languages_have_the_same_ports():
    assert PORTS == xdc_lint.ports(LAB / "rtl" / "heartbeat_top.sv")
    assert len(PORTS) == 7


@pytest.mark.parametrize("old, new, says", [
    ("-period 5.000", "-period 200", "typed the frequency"),
    ("-period 5.000", "-period 0.5", "200 MHz"),
    ("create_clock -name sysclk -period 5.000 [get_ports clk200_p]", "", "no create_clock"),
    ("[get_ports pb]\n# The LEDs", "[get_ports PB]\n# The LEDs", "case sensitive"),
    ("PACKAGE_PIN AT11", "PACKAGE_PIN AW10", "given to both"),
    ("PACKAGE_PIN AU10 IOSTANDARD LVCMOS18", "PACKAGE_PIN AU10", "NSTD-1"),
    ("PACKAGE_PIN AU10 IOSTANDARD LVCMOS18", "IOSTANDARD LVCMOS18", "UCIO-1"),
    ("set_false_path -to [get_ports {led[*]}]", "", "no output delay"),
])
def test_the_checker_catches(old, new, says):
    assert old in GOOD
    found = xdc_lint.lint(PORTS, xdc.parse(GOOD.replace(old, new)), EXPECT)
    assert any(says in f for f in found), found
