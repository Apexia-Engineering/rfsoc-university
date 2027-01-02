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

os.chdir(LAB)
f1map.gates(LAB / "mismatch" / "both.v", "both", LAB / "build" / "gates.v")
subprocess.run(["iverilog", "-g2012", "-o", "build/mismatch.vvp", "mismatch/both.v", "build/gates.v", "mismatch/tb_both.v"], check=True)
sys.exit(subprocess.run(["vvp", "-n", "build/mismatch.vvp"]).returncode)
