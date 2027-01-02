# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F6 module 1: the design works, and every stage of the flow says what it should."""
import subprocess
import sys
from pathlib import Path

import f6lab

LAB = Path(__file__).resolve().parent.parent


def test_simulation():
    f6lab.run(LAB, ["peak_meter"], "peak_meter", "cocotb_peak_meter")


def flow(*args):
    return subprocess.run([sys.executable, str(LAB / "flow.py"), *args], capture_output=True, text=True, cwd=LAB)


def test_flow_passes_and_then_stops_without_a_clock(tmp_path):
    good = flow()
    assert good.returncode == 0, good.stdout + good.stderr
    # mag, best and peak are 16 bits each, count is 4, and the two valid bits make 54.
    assert "54 registers" in good.stdout and "0 latches" in good.stdout

    empty = tmp_path / "empty.xdc"
    empty.write_text("# a constraints file with no clock in it\n")
    bad = flow("--xdc", str(empty), "--keep")
    assert bad.returncode == 1, "a build with no clock constraint must not be called good"
    assert "STOP at timing" in bad.stdout and "54 registers with no clock" in bad.stdout
