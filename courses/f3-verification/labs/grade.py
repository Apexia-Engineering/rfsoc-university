#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Grade a test by the bugs it catches. Run it from a lab folder, or through make.

    python3 ../grade.py                        your test: the good design, then every planted bug
    python3 ../grade.py --good                 your test on the good design only
    python3 ../grade.py --bug drops_last       one bug: show what was changed and what your test said
    python3 ../grade.py --tests solution       the reference test instead of yours
    python3 ../grade.py --hdl vhdl             the VHDL version of the design, on GHDL

A test passes the grade when it passes the good design and fails every broken one. Passing the
good design alone proves nothing, and failing it means the test is checking the wrong thing.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import f3lab  # noqa: E402


def short(text: str, width: int = 88) -> str:
    return text if len(text) <= width else text[: width - 3] + "..."


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tests", default="tests", help="the folder with the test (default: tests)")
    ap.add_argument("--hdl", choices=["sv", "vhdl", "both"], default="sv")
    ap.add_argument("--good", action="store_true", help="only the good design")
    ap.add_argument("--bug", help="only this planted bug, with details")
    ap.add_argument("--bugs", default="bugs.yaml", help="the bug list (default: bugs.yaml)")
    ap.add_argument("--first", action="store_true", help="stop at the first bug missed")
    ap.add_argument("--seed", type=int, default=1, help="cocotb's random seed (default: 1)")
    args = ap.parse_args()

    lab = Path.cwd()
    spec = f3lab.load_bugs(lab / args.bugs)
    hdls = ["sv", "vhdl"] if args.hdl == "both" else [args.hdl]
    verdict = True
    for hdl in hdls:
        verdict &= grade(lab, spec, hdl, args)
    return 0 if verdict else 1


def grade(lab: Path, spec: dict, hdl: str, args) -> bool:
    print(f"{spec['toplevel']}: {f3lab.SIM[hdl]}, test from {args.tests}/")
    bugs = spec["bugs"]
    if args.bug:
        bugs = [b for b in bugs if b["name"] == args.bug]
        if not bugs:
            raise SystemExit(f"no bug called {args.bug}; there are: " + ", ".join(b["name"] for b in spec["bugs"]))
    wide = max(len(b["name"]) for b in spec["bugs"]) + 2
    good_ok = True
    if not args.bug:
        start = time.monotonic()
        r = f3lab.build_and_run(lab, spec, hdl, args.tests, seed=args.seed)
        good_ok = r.passed
        detail = f"{r.tests} test{'s' if r.tests != 1 else ''}, {r.sim_ns:,.0f} ns simulated, {time.monotonic() - start:.1f} s" if r.passed else r.message
        print(f"  {'good design':<{wide}} {'passes' if r.passed else 'FAILS '}  {short(detail)}", flush=True)
        if r.passed and r.sim_ns == 0:
            print("  warning: no time passed in the simulation, so nothing can have been checked")
        if not r.passed:
            print(f"  log: {r.log}")
            print("  Your test does not pass the good design. Put that right before you count bugs.")
            return False
        if args.good:
            return True
    caught = 0
    for bug in bugs:
        r = f3lab.build_and_run(lab, spec, hdl, args.tests, bug=bug, seed=args.seed)
        if r.message.startswith("does not compile"):
            raise SystemExit(f"{bug['name']}: {r.message}")
        caught += not r.passed
        print(f"  {bug['name']:<{wide}} {'MISSED' if r.passed else 'caught'}  {'' if r.passed else short(r.message)}".rstrip(), flush=True)
        if args.first and r.passed:
            return False
        if args.bug:
            print(f"\n  {bug['says']}\n  The design says:\n{indent(bug[hdl]['old'])}\n  The broken copy says:\n{indent(bug[hdl]['new'])}\n  log: {r.log}")
            return True                        # a look, not a grade
    ok = good_ok and caught == len(bugs)
    print(f"  grade: {'PASS' if ok else 'FAIL'}, {caught} of {len(bugs)} planted bugs caught\n")
    return ok


def indent(text: str) -> str:
    return "\n".join("    " + line for line in text.splitlines())


if __name__ == "__main__":
    sys.exit(main())
