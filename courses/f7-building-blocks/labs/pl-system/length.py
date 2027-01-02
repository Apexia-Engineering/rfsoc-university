#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Capture packets of growing length, and count the beats that were lost.

    make length                                one beat per clock, 64-beat FIFO, nobody else at the memory
    python3 length.py --fifo 8                 a FIFO of 2^8 = 256 beats
    python3 length.py --gap 1 --busy 0.3       half the source rate, 30 % of the memory taken by others

Run it with `make length`, or set PYTHONPATH to the labs folder.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import sys
from pathlib import Path

import f7lab

LAB = Path(__file__).resolve().parent


@contextlib.contextmanager
def silence():
    """Send the simulator's own messages nowhere, so only the table is printed."""
    sys.stdout.flush()
    keep = [os.dup(1), os.dup(2)]
    null = os.open(os.devnull, os.O_WRONLY)
    os.dup2(null, 1)
    os.dup2(null, 2)
    try:
        yield
    finally:
        os.dup2(keep[0], 1)
        os.dup2(keep[1], 2)


def measure(fifo: int = 6, gap: int = 0, busy: float = 0.0, hdl: str = "sv") -> list[dict]:
    out = LAB / "build" / f"length_{hdl}_{fifo}_{gap}_{busy}.json"
    out.parent.mkdir(exist_ok=True)
    out.unlink(missing_ok=True)
    os.environ |= {"BENCH_OUT": str(out), "BENCH_GAP": str(gap), "BENCH_BUSY": str(busy), "F7_SRC": "solution"}
    sys.path.insert(0, str(LAB / "tests"))
    from test_pl_system import BLOCKS

    with silence():
        f7lab.run(LAB, hdl, BLOCKS, "pl_system", "bench_length", parameters={"FIFO_LOG2": fifo})
    return json.loads(out.read_text(encoding="utf-8"))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fifo", type=int, default=6, help="FIFO depth as a power of two")
    ap.add_argument("--gap", type=int, default=0, help="idle clocks between two beats of the source")
    ap.add_argument("--busy", type=float, default=0.0, help="share of clocks in which others use the memory")
    args = ap.parse_args()
    print(f"FIFO {1 << args.fifo} beats, source 1 beat in {args.gap + 1} clock(s), memory {100 * args.busy:.0f} % taken by others")
    print("  beats    lost   first gap at sample")
    for r in measure(args.fifo, args.gap, args.busy):
        print(f"{r['beats']:7} {r['dropped']:7}   {'none' if r['first'] is None else r['first']}")


if __name__ == "__main__":
    main()
