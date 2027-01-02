#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Measure read bandwidth against the number of reads in flight, in simulation.

    make sweep

The memory answers 32 clocks after it takes an address, plus one clock to read its RAM, and the
master takes one clock to send the next address. So a burst of L beats takes L + 34 clocks from
start to finish. With K of them in flight the expected share of the bus is K L / (L + 34), and
never above 1.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
LATENCY = 32
OVERHEAD = LATENCY + 2


def measure(hdl: str = "sv") -> list[dict]:
    """Run tests/bench_reads.py in a process of its own, so the simulator's messages stay out of sight."""
    out = LAB / "build" / f"bench_{hdl}.json"
    out.parent.mkdir(exist_ok=True)
    out.unlink(missing_ok=True)
    env = {**os.environ, "BENCH_OUT": str(out), "F7_SRC": "solution"}
    code = (
        "import pathlib, f7lab; f7lab.run(pathlib.Path('.').resolve(), "
        f"{hdl!r}, ['axi_mem'], 'axi_mem', 'bench_reads', parameters={{'LATENCY': {LATENCY}}})"
    )
    done = subprocess.run([sys.executable, "-c", code], cwd=LAB, env=env, capture_output=True, text=True)
    if done.returncode or not out.exists():
        raise SystemExit(done.stdout + done.stderr)
    return json.loads(out.read_text(encoding="utf-8"))


def main() -> None:
    rows = measure()
    print(f"share of the bus, reads {LATENCY} clocks away; in brackets, K L / (L + {OVERHEAD})")
    print("in flight    4 beats          16 beats         64 beats")
    for k in range(1, 9):
        cells = []
        for r in (r for r in rows if r["in_flight"] == k):
            want = min(1.0, k * r["beats"] / (r["beats"] + OVERHEAD))
            cells.append(f"{100 * r['share']:5.1f} % ({100 * want:5.1f})")
        print(f"{k:9}    " + "  ".join(cells))


if __name__ == "__main__":
    main()
