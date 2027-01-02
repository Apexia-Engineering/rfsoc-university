#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Grade a VUnit testbench by the bugs it catches: the seven of module 1, in VHDL.

    python3 grade.py                  your testbench, in tests/
    python3 grade.py --tb solution    the reference

The first run compiles VUnit and OSVVM, which takes a while. After that only the design changes, and
VUnit recompiles only what depends on it.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent))
import f3lab  # noqa: E402

DESIGN = LAB.parent / "architecture"


def run(tb: str, text: str) -> tuple[int, int, str]:
    """Run every test on this version of the design. Returns (tests run, tests failed, first error)."""
    dut = LAB / "build" / "dut" / "packet_sum.vhd"
    dut.parent.mkdir(parents=True, exist_ok=True)
    if not dut.exists() or dut.read_text() != text:
        dut.write_text(text)
    env = {**os.environ, "F3_TB": tb, "F3_DUT": str(dut)}
    cmd = [sys.executable, str(LAB / "run.py"), "--no-color", "--fail-fast", "--output-path", str(LAB / "build" / f"vunit-{tb}")]
    out = subprocess.run(cmd, cwd=LAB, env=env, capture_output=True, text=True)
    log = out.stdout + out.stderr
    passed, failed = (len(re.findall(rf"^{w} \(P=", log, re.M)) for w in ("pass", "fail"))
    if passed + failed == 0:
        raise SystemExit(log[-3000:] + "\ngrade: no test ran")
    error = re.search(r"ERROR - (.*)|(The simulation .*|.*watchdog.*|.*error.*:.*)", log, re.I) if failed else None
    return passed + failed, failed, error.group(1) or error.group(2) if error else ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tb", default="tests")
    ap.add_argument("--first", action="store_true", help="stop at the first bug missed")
    args = ap.parse_args()

    good = (DESIGN / "rtl" / "packet_sum.vhd").read_text()
    print(f"packet_sum: VUnit on GHDL, testbench from {args.tb}/", flush=True)
    n, failed, error = run(args.tb, good)
    print(f"  {'good design':<18} {'FAILS  ' + error if failed else f'passes  {n} tests'}", flush=True)
    if failed:
        return 1
    bugs = f3lab.load_bugs(DESIGN / "bugs.yaml")["bugs"]
    caught = 0
    for bug in bugs:
        _, failed, error = run(args.tb, f3lab.plant(good, bug["vhdl"], bug["name"]))
        caught += bool(failed)
        print(f"  {bug['name']:<18} {'caught  ' + error if failed else 'MISSED'}"[:110], flush=True)
        if args.first and not failed:
            return 1
    print(f"  grade: {'PASS' if caught == len(bugs) else 'FAIL'}, {caught} of {len(bugs)} planted bugs caught")
    return 0 if caught == len(bugs) else 1


if __name__ == "__main__":
    sys.exit(main())
