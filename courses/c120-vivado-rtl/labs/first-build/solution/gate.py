#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Decide whether a build may go on a board.

    python3 gate.py numbers.json --expect expect.json

numbers.json comes from c120::numbers in labs/tcl/c120.tcl. A value Vivado could not give is null.
expect.json is what you worked out before the build: one number of registers, or [lowest, highest]
where the tool has a choice, and the block RAMs if the design has any. Exit code 0: go. Exit code 1: stop.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def judge(n: dict, expect: dict) -> list[str]:
    """Every reason to stop, in plain words. An empty list means go."""
    reasons = []

    # 1. Is this report about the right thing?
    if n["part"] != expect["part"]:
        reasons.append(f"built for {n['part']}, the board has {expect['part']}")

    # 2. Was anything checked? No clock means no requirement, and then nothing can fail.
    for name, period in expect["clocks"].items():
        got = n["clocks"].get(name)
        if got is None:
            reasons.append(f"clock {name} is not defined")
        elif abs(got - period) > 0.001 * period:
            reasons.append(f"clock {name} is checked at {got} ns, the real one has {period} ns")
    for key, what in (("no_clock", "registers without a clock"), ("unconstrained", "unconstrained endpoints")):
        if n[key] is None:
            reasons.append(f"the number of {what} could not be read")
        elif n[key] > 0:
            reasons.append(f"{n[key]} {what}")

    # 3. Did it pass? Infinite or missing slack is not a pass, and slack beyond the period is not real.
    longest = max(n["clocks"].values(), default=0)
    for key, what in (("wns", "setup"), ("whs", "hold")):
        if n[key] is None:
            reasons.append(f"{what} slack has no value, so no path was checked")
        elif n[key] < 0:
            reasons.append(f"{what} timing fails by {-n[key]} ns")
    if n["wns"] is not None and longest and n["wns"] >= longest:
        reasons.append(f"setup slack {n['wns']} ns is as long as the slowest clock's whole period")

    # 4. Is the design still in there, and did Vivado use everything you gave it?
    want = expect["core_registers"]
    low, high = want if isinstance(want, list) else (want, want)
    if not low <= n["core_registers"] <= high:
        reasons.append(f"{n['core_registers']} registers in the core, {want} expected")
    if n["core_bram36"] != expect.get("core_bram36", n["core_bram36"]):
        reasons.append(f"{n['core_bram36']} block RAMs in the core, {expect['core_bram36']} expected")
    if n["critical_warnings"] > 0:
        reasons.append(f"{n['critical_warnings']} critical warnings")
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
