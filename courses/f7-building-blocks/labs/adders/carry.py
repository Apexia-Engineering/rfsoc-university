# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""How long is an adder's path, and how fast could it run? An estimate to make before synthesis.

    python3 carry.py --width 64                     one adder on a -2 part
    python3 carry.py --width 64 --grade 1 --net 0.5 a -1 part, with a longer wire into the adder
    python3 carry.py --levels 4                     plain logic: four LUTs in a row

The cell delays are slow-corner values for UltraScale+ from the timing data of RapidWright, AMD
Research's open-source (Apache 2.0) framework, which fits them to Vivado's own timing reports.
They are typical values for one pin each, rounded to a picosecond. The wire delay is an
assumption: only place and route knows it. Use this to see what matters, and Vivado to sign off.
"""
from __future__ import annotations

import argparse

# ns at the slow corner, by speed grade
CELLS = {
    1: {"clk_to_q": 0.097, "lut": 0.118, "lut_to_carry": 0.152, "start_to_co": 0.240, "hop": 0.030,
        "through": 0.021, "ci_to_sum": 0.146, "s_to_sum": 0.298, "to_ff": 0.031, "lut_to_ff": 0.058, "setup": -0.020},
    2: {"clk_to_q": 0.079, "lut": 0.099, "lut_to_carry": 0.128, "start_to_co": 0.191, "hop": 0.026,
        "through": 0.015, "ci_to_sum": 0.116, "s_to_sum": 0.240, "to_ff": 0.026, "lut_to_ff": 0.048, "setup": -0.025},
}
# The fastest clock the global clock buffers pass (DS926, VCCINT 0.85 V), MHz
CLOCK_TREE_MAX = {1: 667, 2: 775}


def adder_path(width: int, grade: int = 2, net: float = 0.3) -> list[tuple[str, float]]:
    """The pieces of the longest path of a registered WIDTH-bit adder, in ns."""
    c = CELLS[grade]
    blocks = -(-width // 8)
    path = [("flip-flop, clock to Q", c["clk_to_q"]), ("wire to the LUT (assumed)", net),
            ("LUT, into the carry chain", c["lut_to_carry"])]
    if blocks == 1:
        path.append(("one CARRY8, in to sum", c["s_to_sum"]))
    else:
        path += [("first CARRY8, in to carry out", c["start_to_co"]),
                 (f"{blocks - 2} CARRY8 straight through", (blocks - 2) * c["through"]),
                 (f"{blocks - 1} hops between CARRY8", (blocks - 1) * c["hop"]),
                 ("last CARRY8, carry in to sum", c["ci_to_sum"])]
    return path + [("sum to the flip-flop, and its setup", c["to_ff"] + c["setup"])]


def logic_path(levels: int, grade: int = 2, net: float = 0.3) -> list[tuple[str, float]]:
    """A path through `levels` LUTs, each with a wire in front of it."""
    c = CELLS[grade]
    return [("flip-flop, clock to Q", c["clk_to_q"]), (f"{levels} wires (assumed)", levels * net),
            (f"{levels} LUTs", levels * c["lut"]), ("last LUT to the flip-flop, and its setup", c["lut_to_ff"] + c["setup"])]


def fmax(path: list[tuple[str, float]], allowance: float = 0.1) -> float:
    """MHz, after `allowance` ns for clock uncertainty and skew."""
    return 1e3 / (sum(t for _, t in path) + allowance)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--width", type=int, default=64, help="adder width in bits")
    ap.add_argument("--levels", type=int, help="LUT levels of plain logic, instead of an adder")
    ap.add_argument("--grade", type=int, choices=[1, 2], default=2, help="speed grade; 1 is the slower one")
    ap.add_argument("--net", type=float, default=0.3, help="assumed delay of each routed wire, ns")
    args = ap.parse_args()
    path = logic_path(args.levels, args.grade, args.net) if args.levels else adder_path(args.width, args.grade, args.net)
    what = f"{args.levels} LUT levels" if args.levels else f"{args.width}-bit adder"
    print(f"{what}, speed grade -{args.grade}")
    for name, t in path:
        print(f"  {t:6.3f} ns  {name}")
    total = sum(t for _, t in path)
    f = fmax(path)
    print(f"  {total:6.3f} ns  total; with 0.1 ns for uncertainty and skew, {f:.0f} MHz")
    top = CLOCK_TREE_MAX[args.grade]
    if f > top:
        print(f"  the clock buffers stop at {top} MHz, so that is the real limit")


if __name__ == "__main__":
    main()
