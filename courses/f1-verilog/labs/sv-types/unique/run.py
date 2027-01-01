#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Break the promise of a `unique case`, in simulation and in gates."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB.parent))
import f1map  # noqa: E402

os.chdir(LAB)
f1map.gates(LAB / "unique" / "pick.sv", "pick", LAB / "build" / "pick_gates.v")
made = subprocess.run(["iverilog", "-g2012", "-o", "build/pick.vvp", "unique/pick.sv", "build/pick_gates.v", "unique/tb_pick.sv"], capture_output=True, text=True)
print("\n".join(line for line in made.stderr.splitlines() if "unique" in line.split(": ", 1)[-1]))
sys.exit(subprocess.run(["vvp", "-n", "build/pick.vvp"]).returncode or made.returncode)
