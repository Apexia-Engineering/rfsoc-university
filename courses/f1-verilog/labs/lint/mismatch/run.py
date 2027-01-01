#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Simulate a module and the gates Yosys makes from it with the same inputs."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB.parent))
import f1map  # noqa: E402


def main() -> int:
    os.chdir(LAB)
    Path("build").mkdir(exist_ok=True)
    tool = f1map.find_yosys()
    if tool is None:
        sys.exit("mismatch: Yosys is not installed. In the course's virtual environment: pip install yowasp-yosys")
    subprocess.run([tool, "-q", "-p", "read_verilog mismatch/both.v; synth -top both; rename both both_gates; write_verilog -noattr build/gates.v"], check=True)
    subprocess.run(["iverilog", "-g2012", "-o", "build/mismatch.vvp", "mismatch/both.v", "build/gates.v", "mismatch/tb_both.v"], check=True)
    return subprocess.run(["vvp", "-n", "build/mismatch.vvp"]).returncode


if __name__ == "__main__":
    sys.exit(main())
