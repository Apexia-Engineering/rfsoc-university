#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Ask Yosys how many DSP slices a multiplier or a filter needs on UltraScale+.

    python3 count.py mult 16 18        one multiplier, by the widths of its inputs
    python3 count.py --table           the table in the lesson
    python3 count.py --fir             one 16-tap filter with five choices of data type

Yosys stands in for Vivado here. It maps multipliers to DSP48E2 by the same 27 by 18 bit
hardware, but the two tools split wide ones differently, so treat a count above 1 as close.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
from pathlib import Path

LAB = Path(__file__).resolve().parent
YOSYS = shutil.which("yosys") or shutil.which("yowasp-yosys") or "yowasp-yosys"


def dsps(jobs: list[tuple[str, dict[str, int]]]) -> list[int]:
    """DSP48E2 count for each (module, parameters). One Yosys process does them all."""
    script = []
    for n, (top, params) in enumerate(jobs):
        sets = " ".join(f"-set {k} {v}" for k, v in params.items())
        script += ["design -reset", f"read_verilog rtl/{top}.v", f"chparam {sets} {top}",
                   # Stop once the DSPs are placed: LUTs and registers do not change their number.
                   f"synth_xilinx -family xcup -top {top} -flatten -noiopad -run begin:map_memory",
                   f"log job {n}", "stat"]
    done = subprocess.run([YOSYS, "-Q", "-T", "-p", "; ".join(script)], cwd=LAB, text=True,
                          capture_output=True, check=False)
    if done.returncode:
        raise RuntimeError(done.stdout[-2000:] + done.stderr[-2000:])
    counts = []
    for n in range(len(jobs)):
        part = done.stdout.split(f"job {n}\n", 1)[1].split("job ", 1)[0]
        stat = part[part.index("Printing statistics"):]
        m = re.search(r"^\s*(\d+)\s+(?:\S+\s+)?DSP48E2\s*$|DSP48E2\s+(\d+)\s*$", stat, re.M)
        counts.append(int(next(g for g in m.groups() if g)) if m else 0)
    return counts


MULTS = [(16, 16), (18, 18), (24, 18), (27, 18), (28, 18), (27, 19), (32, 18), (36, 16), (56, 16), (32, 32), (35, 27), (53, 53)]

FIRS = [
    ("16-bit data, 16-bit coefficients, symmetry used", dict(XW=16, CW=16, SYMMETRIC=1)),
    ("16-bit data, 16-bit coefficients", dict(XW=16, CW=16, SYMMETRIC=0)),
    ("16-bit data, 24-bit coefficients", dict(XW=16, CW=24, SYMMETRIC=0)),
    ("32-bit data, 16-bit coefficients", dict(XW=32, CW=16, SYMMETRIC=0)),
    ("32-bit data, 32-bit coefficients", dict(XW=32, CW=32, SYMMETRIC=0)),
]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("what", nargs="*", help="mult A B")
    ap.add_argument("--table", action="store_true")
    ap.add_argument("--fir", action="store_true")
    args = ap.parse_args(argv)
    if args.table:
        for (a, b), n in zip(MULTS, dsps([("mult", dict(A=a, B=b)) for a, b in MULTS])):
            print(f"{a:3d} x {b:2d} bits: {n} DSP48E2")
    elif args.fir:
        for (name, _), n in zip(FIRS, dsps([("fir_types", p) for _, p in FIRS])):
            print(f"{n:4d} DSP48E2   {name}")
    elif len(args.what) == 3 and args.what[0] == "mult":
        print(dsps([("mult", dict(A=int(args.what[1]), B=int(args.what[2])))])[0])
    else:
        ap.error("try: count.py mult 16 18, count.py --table or count.py --fir")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
