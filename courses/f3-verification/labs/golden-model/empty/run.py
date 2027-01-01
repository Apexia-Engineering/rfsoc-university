# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Run the three empty tests and print cocotb's own summary table."""
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB.parent))
import f3lab  # noqa: E402

spec = {"toplevel": "round_gain", "sources": ["round_gain"], "test": "test_empty"}
r = f3lab.build_and_run(LAB, spec, "sv", "empty")
lines = r.log.read_text().splitlines()
first = next(i for i, line in enumerate(lines) if "** TEST" in line) - 1
for line in lines[first:]:
    if "**" in line:
        print(line[line.index("**"):])
sys.exit(0 if r.passed else 1)
