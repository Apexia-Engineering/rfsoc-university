# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Weigh every module in rtl/zoo.sv with Yosys, and score your guesses.

    python weigh.py            print what each module costs
    python weigh.py --score    compare with guesses.txt
    python weigh.py --test     check the numbers printed in the lesson (CI)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import f1lab

LAB = Path(__file__).resolve().parent
ZOO = LAB / "rtl" / "zoo.sv"

# LUTs in the lesson's table. Another version of Yosys may differ a little, so the
# test allows 25 % or 2 LUTs. That is also about how well you should try to guess.
LESSON = {
    "mux2_8bit": 8, "mux4_8bit": 8, "add_8bit": 8, "add_32bit": 32, "equals_868": 9, "greater_16bit": 12,
    "times_8": 0, "shift_any": 41, "add_or_sub_v1": 18, "add_or_sub_v2": 8, "remainder_by_10": 29, "divide_8bit": 78,
}


def verdict(guess: int, real: int) -> str:
    lo, hi = sorted((max(guess, 1), max(real, 1)))
    if hi <= 1.5 * lo or hi - lo <= 2:
        return "good eye"
    if hi <= 3 * lo:
        return "close"
    return "look again: what is in there that you did not count?"


def main() -> int:
    names = re.findall(r"^module (\w+)", ZOO.read_text(encoding="utf-8"), re.M)
    costs = f1lab.costs([ZOO], names)
    if costs is None:
        print("SKIPPED: Yosys is not installed (pip install yowasp-yosys)")
        return 0
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "--score":
        rows = [line.split("#")[0].split() for line in (LAB / "guesses.txt").read_text(encoding="utf-8").splitlines()]
        guesses = {r[0]: int(r[1]) for r in rows if len(r) > 1}
        if not guesses:
            print("Write some numbers in guesses.txt first")
            return 1
        print(f"{'module':17}{'you':>6}{'Yosys':>7}")
        for name, guess in guesses.items():
            print(f"{name:17}{guess:>6}{costs[name]['luts']:>7}  {verdict(guess, costs[name]['luts'])}")
        return 0
    bad = 0
    for name in names:
        c = costs[name]
        note = ""
        if mode == "--test":
            ok = abs(c["luts"] - LESSON[name]) <= max(2, 0.25 * LESSON[name]) and c["ffs"] == 0 and c["latches"] == 0
            bad += not ok
            note = "" if ok else f"   FAIL: the lesson says {LESSON[name]} LUTs, no flip-flops and no latches"
        print(f"{name:17} {f1lab.describe(c)}{note}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
