#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Decide whether a build may go on a board.

    python3 gate.py numbers.json --expect expect.json

numbers.json comes from c120::numbers in labs/tcl/c120.tcl. A value Vivado could not give is null.
expect.json is what you worked out before the build. Exit code 0: go. Exit code 1: stop.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def judge(n: dict, expect: dict) -> list[str]:
    """Every reason to stop, in plain words. An empty list means go.

    n has: part, clocks {name: period in ns}, wns, whs, no_clock, unconstrained,
    critical_warnings, core_registers. Any of them can be None.
    """
    reasons = []
    # This is the gate most people start with. It lets nine of the ten bad builds in builds/ through.
    if n["wns"] is not None and n["wns"] < 0:
        reasons.append(f"setup timing fails by {-n['wns']} ns")
    # Your code. For each build that `make judge` lets through and should not, ask what the first
    # thing is that a careful engineer would have looked at, and check that.
    return reasons


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("numbers", type=Path)
    ap.add_argument("--expect", type=Path, required=True)
    a = ap.parse_args()
    reasons = judge(json.loads(a.numbers.read_text()), json.loads(a.expect.read_text()))
    for r in reasons:
        print(f"STOP: {r}")
    if not reasons:
        print("GO: every check passed")
    return 1 if reasons else 0


if __name__ == "__main__":
    sys.exit(main())
