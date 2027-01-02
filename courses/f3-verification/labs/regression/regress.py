#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Run sync_fifo through many seeds, at one or more depths. The exit code is 0 only if all pass.

    python3 regress.py                         seeds 1 to 200, depth 16, your design in rtl/
    python3 regress.py --seeds 1:1000          more of them
    python3 regress.py --seed 20 --waves       one seed again, with a waveform to look at
    python3 regress.py --depth 4 16 64         the same traffic on smaller and larger FIFOs
    python3 regress.py --random 500            500 seeds nobody has run before. It prints which
    python3 regress.py --rtl solution          the fixed design
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent))
import f3lab  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", default="1:200", help="first:last")
    ap.add_argument("--seed", type=int, help="only this one")
    ap.add_argument("--random", type=int, metavar="N", help="N seeds, starting from the clock on the wall")
    ap.add_argument("--depth", type=int, nargs="+", default=[16])
    ap.add_argument("--rtl", default="rtl")
    ap.add_argument("--waves", action="store_true")
    ap.add_argument("--show", type=int, default=5, help="how many failing seeds to print (default: 5)")
    args = ap.parse_args()

    seeds = f"{args.seed}:{args.seed}" if args.seed is not None else args.seeds
    if args.random:
        start = int(time.time())
        seeds = f"{start}:{start + args.random - 1}"
        print(f"seeds {seeds}   (to repeat this run: python3 regress.py --seeds {seeds})")
    ok = True
    for depth in args.depth:
        spec = {"toplevel": "sync_fifo", "sources": [f"../{args.rtl}/sync_fifo"], "test": "test_sync_fifo", "parameters": {"DEPTH": depth}}
        r = f3lab.build_and_run(LAB, spec, "sv", "tests", waves=args.waves, env={"SEEDS": seeds})
        lines = r.log.read_text(errors="replace").splitlines() if r.log else []
        fails = [line for line in lines if line.startswith("SEED ")]
        total = next((line[6:] for line in lines if line.startswith("SEEDS ")), r.message)
        for line in fails[: args.show]:
            print(f"  {line.lower()}")
        if len(fails) > args.show:
            print(f"  ... and {len(fails) - args.show} more")
        print(f"depth {depth}: {'PASS' if r.passed else 'FAIL'}, {total}", flush=True)
        ok &= r.passed
        if args.waves:
            print(f"  waveform: {next(iter(r.log.parent.glob('*.fst')), 'none')}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
