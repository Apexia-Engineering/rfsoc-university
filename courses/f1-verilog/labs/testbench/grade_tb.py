#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Grade a testbench by the bugs it catches (F1 module 9).

    python3 grade_tb.py rtl/tb_avg4.sv

Runs the testbench on Icarus Verilog with dut/avg4.sv, which it must pass, and with every broken
copy in dut/mutants/, each of which it must fail. A run passes or fails by its exit status and
nothing else, because that is all make and CI look at: 0 is a pass, anything else is a failure.
A run that has not ended after ten seconds counts as caught, with a note: it cannot pass.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent


def run(tb: Path, dut: Path) -> tuple[bool, str]:
    """True when the run exits with status 0, with the line that matters."""
    out = LAB / "build" / f"{dut.stem}.vvp"
    out.parent.mkdir(exist_ok=True)
    made = subprocess.run(["iverilog", "-g2012", "-s", "tb_avg4", "-o", str(out), str(dut), str(tb)], capture_output=True, text=True)
    if made.returncode:
        sys.exit(f"grade_tb: {tb.name} does not compile:\n{made.stdout}{made.stderr}")
    try:
        r = subprocess.run(["vvp", "-n", str(out)], capture_output=True, text=True, timeout=10)
    except subprocess.TimeoutExpired:
        return False, "it never finished: add a timeout"
    lines = (r.stdout + r.stderr).splitlines()
    loud = next((line for line in lines if line.startswith(("ERROR", "FAIL", "FATAL"))), "")
    last = next((line for line in reversed(lines) if line.startswith(("PASS", "FAIL", "FATAL"))), "")
    if r.returncode == 0 and loud:
        return True, f"it printed '{loud.split(': ', 1)[-1]}' and still exited with status 0"
    return r.returncode == 0, loud or last


def main() -> int:
    tb = Path(sys.argv[1] if len(sys.argv) > 1 else "rtl/tb_avg4.sv").resolve()
    good, said = run(tb, LAB / "dut" / "avg4.sv")
    print(f"{'the correct design':<20} {'passes' if good else 'FAILS':<8} {said}")
    mutants = sorted((LAB / "dut" / "mutants").glob("*.sv"))
    caught = 0
    for m in mutants:
        passed, said = run(tb, m)
        caught += not passed
        print(f"{m.stem:<20} {'MISSED' if passed else 'caught':<8} {said if 'status 0' in said or not passed else ''}".rstrip())
    ok = good and caught == len(mutants)
    print(f"\ngrade_tb: {'PASS' if ok else 'FAIL'}: {caught} of {len(mutants)} broken designs caught")
    if not good:
        print("grade_tb: your testbench fails the correct design. Fix that first: it is checking the wrong thing")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
