#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Grade a testbench by the bugs it catches (F2 module 13).

    python3 grade_tb.py rtl/tb_updown.vhd

Runs the testbench against dut/updown.vhd, which must pass, and against every
file in dut/mutants/, each of which must fail. A run fails when GHDL stops on an
assertion of severity error or worse, or never prints "tb_updown done".
Exit status 0 means the testbench passed the good counter and caught every bug.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
GHDL = "ghdl"


def run(tb: Path, dut: Path) -> tuple[bool, str]:
    """True when the testbench passes on this design, with GHDL's last line."""
    work = LAB / "build" / dut.stem
    work.mkdir(parents=True, exist_ok=True)
    flags = ["--std=08", f"--workdir={work}"]
    for cmd in (["-a", *flags, str(dut), str(tb)], ["-e", *flags, "tb_updown"]):
        r = subprocess.run([GHDL, *cmd], capture_output=True, text=True, cwd=LAB)
        if r.returncode:
            return False, (r.stderr or r.stdout).strip().splitlines()[0]
    r = subprocess.run(
        [GHDL, "-r", *flags, "tb_updown", "--assert-level=error", "--stop-time=100us"],
        capture_output=True, text=True, cwd=LAB,
    )
    out = (r.stdout + r.stderr).strip().splitlines()
    errors = [line for line in out if "(assertion error)" in line or "(assertion failure)" in line]
    passed = r.returncode == 0 and not errors and any("tb_updown done" in line for line in out)
    return passed, (errors[0] if errors else out[-1] if out else "no output")


def main() -> int:
    tb = (Path.cwd() / sys.argv[1]).resolve() if len(sys.argv) > 1 else LAB / "rtl" / "tb_updown.vhd"
    good_ok, good_msg = run(tb, LAB / "dut" / "updown.vhd")
    print(f"{'good counter':<20} {'passes' if good_ok else 'FAILS'}  {good_msg}")
    caught = 0
    mutants = sorted((LAB / "dut" / "mutants").glob("*.vhd"))
    for m in mutants:
        failed = not run(tb, m)[0]
        caught += failed
        print(f"{m.stem:<20} {'caught' if failed else 'MISSED'}")
    verdict = good_ok and caught == len(mutants)
    print(f"\ngrade_tb: {'PASS' if verdict else 'FAIL'}: good counter {'passes' if good_ok else 'fails'}, "
          f"{caught} of {len(mutants)} broken counters caught")
    if not good_ok:
        print("grade_tb: a testbench that fails the good counter is checking the wrong thing; fix that first")
    return 0 if verdict else 1


if __name__ == "__main__":
    sys.exit(main())
