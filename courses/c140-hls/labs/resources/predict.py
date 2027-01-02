#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What should the synthesis report say? Work it out first, from the code and the widths.

    python3 predict.py --trip 1024 --depth 4 --mul 16x16 --mul 16x16 --array 1024x16 --array 1024x16
    python3 predict.py --trip 4096 --ii 2 --mul 28x18 --clock 250

It uses estimate.py: your version in src/, or the reference with H140_SRC=solution. Parts are the
counts of an XCZU48DR. What it cannot know is the LUTs, and how the tool shares or trims things.
So treat a report that disagrees as a question, not as a mistake.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
PART = {"DSP": 4272, "BRAM18": 2160, "FF": 850560}  # XCZU48DR, AMD DS889


def load_estimate():
    path = HERE / os.environ.get("H140_SRC", "src") / "estimate.py"
    spec = importlib.util.spec_from_file_location("estimate", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def pair(text: str) -> tuple[int, int]:
    a, b = text.lower().split("x")
    return int(a), int(b)


def main() -> None:
    e = load_estimate()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--clock", type=float, default=307.2, help="MHz")
    ap.add_argument("--trip", type=int, default=1024, help="iterations")
    ap.add_argument("--ii", type=int, default=1)
    ap.add_argument("--depth", type=int, default=5, help="clocks for one iteration")
    ap.add_argument("--samples", type=int, default=1, help="samples in one iteration")
    ap.add_argument("--mul", type=pair, action="append", default=[], metavar="AxB", help="a product in the loop, bits x bits")
    ap.add_argument("--array", type=pair, action="append", default=[], metavar="WxB", help="an array inside the design, words x bits")
    ap.add_argument("--partition", type=pair, action="append", default=[], metavar="WxB", help="an array partitioned completely")
    a = ap.parse_args()
    clocks = (a.trip - 1) * a.ii + a.depth
    # II clocks for each iteration: one multiplier can serve II products.
    dsp = -(-sum(e.dsp_slices(*m) for m in a.mul) // a.ii)
    bram = sum(e.bram18(*m) for m in a.array)
    ff = sum(e.partition_registers(*m) for m in a.partition)
    print(f"clock        {1000 / a.clock:.3f} ns; the tool schedules into {730 / a.clock:.3f} ns of it (27 % uncertainty)")
    print(f"loop         {clocks} clocks, {clocks / a.clock:.3f} us")
    print(f"throughput   {e.msps(a.clock, a.ii, a.samples):.1f} MSPS while the loop runs")
    for name, n in (("DSP", dsp), ("BRAM18", bram), ("FF", ff)):
        note = " for partitioned arrays alone" if name == "FF" else ""
        print(f"{name:<12} {n}{note}, {100 * n / PART[name]:.2f} % of the part")


if __name__ == "__main__":
    main()
