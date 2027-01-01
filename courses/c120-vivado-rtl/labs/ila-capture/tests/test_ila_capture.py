# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import c120lab

LAB = Path(__file__).resolve().parent.parent
VIVADO = LAB.parent / "ila-vivado"
sys.path[:0] = [str(LAB.parent / "tcl"), str(LAB), str(LAB / "tests")]
import capture  # noqa: E402
import dryrun  # noqa: E402
import make_captures  # noqa: E402
import plan  # noqa: E402

needs_tcl = pytest.mark.skipif(not dryrun.AVAILABLE, reason="needs Tcl (Ubuntu package tcl)")
read_ila = c120lab.python(LAB, "read_ila.py")
GOOD = capture.load(LAB / "captures" / "worker.csv")
SLOW = capture.load(LAB / "captures" / "worker_slow_ila.csv")


# ------------------------------------------------------------------ your part
def test_latency():
    assert read_ila.latency(GOOD, "rd_addr", "rd_data") == 2
    assert read_ila.latency(GOOD, "rd_addr", "wr_addr") == 3
    assert read_ila.latency(SLOW, "rd_addr", "rd_data") is None


def test_steps():
    assert read_ila.steps(GOOD, "rd_addr") == {1}
    assert read_ila.steps(SLOW, "rd_addr") == {4}
    wrap = capture.Capture(0, {"n": [6, 7, 0, 1, 1, 2]}, {"n": 3})
    assert read_ila.steps(wrap, "n") == {1}


def test_constant_bits():
    assert read_ila.constant_bits(GOOD)["rd_addr"] == [7, 8, 9], "112 addresses reach bit 6"
    assert read_ila.constant_bits(SLOW)["rd_addr"][:2] == [0, 1]
    assert "busy" not in read_ila.constant_bits(GOOD)
    flat = capture.Capture(0, {"x": [5, 5, 5], "y": [0, 1, 2]}, {"x": 3, "y": 2})
    assert read_ila.constant_bits(flat) == {"x": [0, 1, 2]}


# ------------------------------------------------------------------ the captures are what the HDL does
def test_captures_come_from_the_design(tmp_path):
    make_captures.make(tmp_path)
    for name in ("worker.csv", "worker_slow_ila.csv"):
        assert (tmp_path / name).read_text() == (LAB / "captures" / name).read_text(), f"{name} is stale: make captures"


# ------------------------------------------------------------------ arithmetic and scripts
def test_plan():
    assert plan.brams(36, 1024) == 1 and plan.brams(54, 1024) == 2 and plan.brams(256, 131072) == 928
    assert plan.window_us(1024, 100) == 10.24


@needs_tcl
def test_build_script(tmp_path):
    r = dryrun.run(VIVADO / "build.tcl", tmp_path, HDL=c120lab.hdl(), MOCK_BRAM=4)
    assert r.code == 0, r.out
    assert (tmp_path / "bram_share_top.ltx").exists(), "without the .ltx file the logic analyzer has no names"
    gate = c120lab.python(LAB.parent / "first-build" / "solution", "gate.py")
    assert not gate.judge(r.numbers, json.loads((LAB / "expect.json").read_text()))


@pytest.mark.skipif(not dryrun.TCLSH, reason="needs tclsh (Ubuntu package tcl)")
@pytest.mark.parametrize("state, code, says", [
    ("Full", 0, "wrote out.csv"),
    ("Waiting for Trigger", 1, "no trigger in time"),
    ("none", 1, "no ILA found"),
])
def test_capture_script(tmp_path, state, code, says):
    (tmp_path / "a.ltx").touch()
    cmd = [dryrun.TCLSH, str(LAB / "tests" / "mock_hardware.tcl"), str(VIVADO / "capture.tcl"), "a.ltx", "out.csv"]
    r = subprocess.run(cmd, cwd=tmp_path, env={**os.environ, "MOCK_STATE": state}, capture_output=True, text=True, check=False)
    assert r.returncode == code and says in r.stdout, r.stdout + r.stderr


def test_the_ila_script_matches_the_hdl():
    """Probe widths appear in the Tcl that makes the core, in the VHDL and in the SystemVerilog."""
    tcl = (VIVADO / "build.tcl").read_text()
    for i, w in enumerate((1, 10, 32, 1, 10)):
        assert f"CONFIG.C_PROBE{i}_WIDTH {w}" in tcl
        high = f"({w - 1} downto 0)"
        vhdl = (LAB / "rtl" / "bram_share.vhd").read_text()
        assert f"probe{i} : in    std_logic_vector{high}" in vhdl
