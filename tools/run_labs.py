#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Find labs by their lab.yaml and run `make test` in each (or the lab.yaml `target`).

    python tools/run_labs.py --ci sim            run every sim lab, stop on nothing, report all
    python tools/run_labs.py --ci sim --shard 2/8   run the second eighth of them (CI splits the work)
    python tools/run_labs.py --ci vivado --list  print the matching lab folders as JSON (CI matrix)
    python tools/run_labs.py path/to/lab         run one lab
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def find_labs(ci: str | None) -> list[Path]:
    """Every lab under courses/, and the shared Tier 1 capstone core."""
    labs = []
    for meta in [*sorted((ROOT / "courses").glob("*/labs/*/lab.yaml")), ROOT / "capstone" / "lab.yaml"]:
        if "_template" in meta.parts or not meta.is_file():
            continue
        info = yaml.safe_load(meta.read_text(encoding="utf-8")) or {}
        if ci is None or info.get("ci") == ci:
            labs.append(meta.parent)
    return labs


def target(lab: Path) -> str:
    """The make target CI runs: `test` unless lab.yaml names another (F2 labs use `check`)."""
    info = yaml.safe_load((lab / "lab.yaml").read_text(encoding="utf-8")) or {}
    return str(info.get("target", "test"))


def run(lab: Path) -> tuple[bool, float]:
    start = time.monotonic()
    print(f"\n=== {lab.relative_to(ROOT)} ===", flush=True)
    result = subprocess.run(["make", "-C", str(lab), target(lab), f"PYTHON={sys.executable}"])
    subprocess.run(["make", "-C", str(lab), "clean"], stdout=subprocess.DEVNULL)
    return result.returncode == 0, time.monotonic() - start


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("labs", nargs="*", type=Path, help="lab folders (default: discover by --ci)")
    ap.add_argument("--ci", choices=["sim", "vivado", "board"], help="only labs with this ci value")
    ap.add_argument("--list", action="store_true", help="print matching lab folders as JSON and exit")
    ap.add_argument("--shard", metavar="I/N", help="only every Nth lab, starting with the Ith (1 to N)")
    args = ap.parse_args()

    labs = [p.resolve() for p in args.labs] or find_labs(args.ci)
    if args.shard:
        index, count = (int(x) for x in args.shard.split("/"))
        if not 1 <= index <= count:
            ap.error("--shard I/N needs 1 <= I <= N")
        labs = labs[index - 1 :: count]
    if args.list:
        print(json.dumps([str(p.relative_to(ROOT)) for p in labs]))
        return 0
    if not labs:
        print("no labs matched")
        return 0

    results = [(lab, *run(lab)) for lab in labs]
    print("\n--- summary ---")
    for lab, ok, secs in results:
        print(f"{'PASS' if ok else 'FAIL'}  {secs:6.1f} s  {lab.relative_to(ROOT)}")
    failed = sum(1 for _, ok, _ in results if not ok)
    print(f"{len(results) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
