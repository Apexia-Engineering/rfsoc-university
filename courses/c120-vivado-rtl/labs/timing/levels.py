#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""How long is the longest path, and which clock could it live with? 120 module 13.

    python3 levels.py                 level_trigger in rtl/ and in solution/
    python3 levels.py --budget        what one clock period holds, by itself

The cells come from Yosys, an open synthesizer. The nanoseconds do not: they come from one
number you choose, the cost of a LUT and the wire behind it. AMD's methodology guide calls
500 ps one or two levels of logic, so the two ends of the range are 0.25 and 0.5 ns.
Vivado's timing report is the only one that counts.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent))
import rflab  # noqa: E402

CLOCKS = (307.2, 491.52)
FIXED = 0.15                                # clock to output, set-up and uncertainty, ns
LUT_FAST, LUT_SLOW = 0.25, 0.50


def levels_that_fit(mhz: float, cost: float) -> int:
    return int((1000 / mhz - FIXED) / cost)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--budget", action="store_true")
    a = ap.parse_args(argv)
    for mhz in CLOCKS:
        print(f"{mhz:7.2f} MHz: {1000 / mhz:.3f} ns, room for {levels_that_fit(mhz, LUT_SLOW)} levels of logic "
              f"if each costs {LUT_SLOW} ns, {levels_that_fit(mhz, LUT_FAST)} if it costs {LUT_FAST} ns")
    if a.budget:
        return 0
    hdl = rflab.languages()[0]
    print(f"\n{'':10}{'LUTs in the path':>18}{'CARRY8':>8}{'LUTs':>7}{'registers':>11}")
    for src in ("rtl", "solution"):
        os.environ["RFLAB_SRC"] = src
        d = rflab.depth(rflab.netlist(LAB, hdl, ["level_trigger"], "level_trigger", {"LANES": 8}))
        print(f"{src:10}{d['luts_in_path']:>18}{d['carry8_in_path']:>8}{d['lut']:>7}{d['ff']:>11}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
