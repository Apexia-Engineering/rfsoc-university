# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Run the phases demo on Icarus and print its table."""
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB.parent))
import f3lab  # noqa: E402

spec = {"toplevel": "phases", "sources": ["../phases/phases"], "test": "test_phases"}
r = f3lab.build_and_run(LAB, spec, "sv", "phases")
for line in r.log.read_text().splitlines():
    if line.startswith("PHASE "):
        print(line[6:])
print(f"phases: {'PASS' if r.passed else 'FAIL ' + r.message}")
sys.exit(0 if r.passed else 1)
