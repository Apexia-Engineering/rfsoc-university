#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Setup and hold slack of one register-to-register path, with every term shown.

    python slack.py                          the worked example of F6 module 11
    python slack.py --period 4.0             the same path with a slower clock
    python slack.py --edges 6 4              which edges a 6 ns and a 4 ns clock are timed on
    python slack.py --edges 10 10 --mcp 3    the same clock with a multicycle path of 3
    python slack.py --edges 10 10 --mcp 3 --mcp-hold 2

The arithmetic is the one AMD documents in UG906 and UG903:

    setup slack = (requirement + capture clock + pessimism removed - uncertainty - setup) - (launch clock + data)
    hold slack  = (launch clock + data) - (requirement + capture clock - pessimism removed + uncertainty + hold)

Setup uses the slowest data and launch clock and the fastest capture clock. Hold
uses the opposite. The delays in LONG and SHORT are round numbers
for learning, not those of a real chip.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, replace
from fractions import Fraction
from math import lcm


# ------------------------------------------------------------------- which edges
def edges(t_launch: float, t_capture: float, shift: float = 0.0, setup: int = 1, hold: int = 0,
          setup_on: str = "end", hold_on: str = "start") -> tuple[float, float]:
    """(setup requirement, hold requirement) in ns between the rising edges of two clocks.

    `shift` delays the capture clock. `setup` and `hold` are set_multicycle_path
    multipliers; `setup_on` and `hold_on` say which clock they count: "start" is
    the launch clock, "end" the capture clock. Vivado's defaults are the ones here.
    """
    a, b = Fraction(str(t_launch)), Fraction(str(t_capture))
    s = Fraction(str(shift))
    den = lcm(a.denominator, b.denominator)
    common = Fraction(lcm(int(a * den), int(b * den)), den)
    best_setup = best_hold = None
    launch = Fraction(0)
    while launch < common:
        k = (launch - s) // b + 1                    # the first capture edge after this launch edge
        need = k * b + s - launch
        launch += a
        if need > a:
            continue                                 # a later launch edge is closer: that pair counts, not this one
        need += (setup - 1) * (b if setup_on == "end" else a)
        # Two hold checks follow from each setup check: the same launch edge against the capture
        # edge before, and the next launch edge against the same capture edge. Keep the worse.
        stay = max(need - b, need - a) - hold * (a if hold_on == "start" else b)
        best_setup = need if best_setup is None else min(best_setup, need)
        best_hold = stay if best_hold is None else max(best_hold, stay)
    return float(best_setup), float(best_hold)


# ------------------------------------------------------------------- one path
@dataclass
class Corner:
    """(shortest, longest) delay in ns at one process, voltage and temperature."""

    name: str
    launch: tuple[float, float]      # clock source to the launching flip-flop
    capture: tuple[float, float]     # clock source to the capturing flip-flop
    shared: tuple[float, float]      # the part of both clock paths that is the same wire
    data: tuple[float, float]        # clock to Q, logic and nets
    setup: float
    hold: float

    @property
    def cpr(self) -> float:
        """Clock pessimism removal: one wire cannot be slow and fast at the same moment."""
        return self.shared[1] - self.shared[0]


# Two paths between the same two regions of a chip, on the same clock: one with several
# LUTs, one straight from a flip-flop to the next.
LONG = [
    Corner("slow", (2.10, 2.40), (2.05, 2.34), (1.50, 1.72), (2.20, 2.76), 0.03, 0.05),
    Corner("fast", (1.20, 1.36), (1.26, 1.43), (0.86, 0.97), (1.15, 1.42), 0.02, 0.04),
]
SHORT = [
    Corner("slow", (2.10, 2.40), (2.05, 2.34), (1.50, 1.72), (0.34, 0.42), 0.03, 0.05),
    Corner("fast", (1.20, 1.36), (1.26, 1.43), (0.86, 0.97), (0.19, 0.24), 0.02, 0.04),
]


def setup_slack(c: Corner, req: float, unc: float) -> float:
    return (req + c.capture[0] + c.cpr - unc - c.setup) - (c.launch[1] + c.data[1])


def hold_slack(c: Corner, req: float, unc: float) -> float:
    return (c.launch[0] + c.data[0]) - (req + c.capture[1] - c.cpr + unc + c.hold)


def explain(c: Corner, kind: str, req: float, unc: float) -> str:
    """The same sum as Vivado's path report, one line per term."""
    if kind == "setup":
        arrival = [("launch edge", 0.0), ("launch clock, longest", c.launch[1]), ("clock to Q, logic, nets, longest", c.data[1])]
        needed = [("capture edge", req), ("capture clock, shortest", c.capture[0]), ("clock pessimism removed", c.cpr), ("clock uncertainty", -unc), ("setup time", -c.setup)]
    else:
        arrival = [("launch edge", 0.0), ("launch clock, shortest", c.launch[0]), ("clock to Q, logic, nets, shortest", c.data[0])]
        needed = [("capture edge", req), ("capture clock, longest", c.capture[1]), ("clock pessimism removed", -c.cpr), ("clock uncertainty", unc), ("hold time", c.hold)]
    a, r = sum(v for _, v in arrival), sum(v for _, v in needed)
    slack = r - a if kind == "setup" else a - r
    rows = [f"{kind} at the {c.name} corner"]
    for title, terms, total in (("data arrives", arrival, a), ("data is needed", needed, r)):
        rows += [f"  {name:36}{v:8.3f}" for name, v in terms] + [f"  {title:36}{total:16.3f}"]
    rows.append(f"  slack ({'MET' if slack >= 0 else 'VIOLATED'}) {'needed - arrives' if kind == 'setup' else 'arrives - needed':>21}{slack:16.3f}")
    return "\n".join(rows)


def worst(corners: list[Corner], setup_req: float, hold_req: float, unc: float) -> tuple[float, float]:
    """(worst setup slack, worst hold slack) over these corners. Hold inside one clock has no uncertainty term here."""
    return min(setup_slack(c, setup_req, unc) for c in corners), min(hold_slack(c, hold_req, 0.0) for c in corners)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--period", type=float, default=3.255)
    p.add_argument("--uncertainty", type=float, default=0.035)
    p.add_argument("--add-delay", type=float, default=0.0, help="extra data delay in ns, at both corners")
    p.add_argument("--edges", type=float, nargs=2, metavar=("LAUNCH", "CAPTURE"), help="two periods in ns: print the requirements and stop")
    p.add_argument("--shift", type=float, default=0.0, help="delay of the capture clock's edges, ns")
    p.add_argument("--mcp", type=int, default=1, help="set_multicycle_path -setup value")
    p.add_argument("--mcp-hold", type=int, default=0, help="set_multicycle_path -hold value")
    p.add_argument("--setup-start", action="store_true", help="-start on the setup multicycle")
    p.add_argument("--hold-end", action="store_true", help="-end on the hold multicycle")
    a = p.parse_args()
    if a.edges:
        s, h = edges(*a.edges, a.shift, a.mcp, a.mcp_hold, "start" if a.setup_start else "end", "end" if a.hold_end else "start")
        print(f"setup requirement {s:7.3f} ns\nhold requirement  {h:7.3f} ns")
        return 0
    paths = {name: [replace(c, data=(c.data[0] + a.add_delay, c.data[1] + a.add_delay)) for c in path]
             for name, path in (("long", LONG), ("short", SHORT))}
    print("LONG PATH,", explain(paths["long"][0], "setup", a.period, a.uncertainty))
    print("\nSHORT PATH,", explain(paths["short"][1], "hold", 0.0, 0.0))
    print("\npath   corner   setup slack   hold slack")
    for name, path in paths.items():
        for c in path:
            print(f"{name:7}{c.name:6}{setup_slack(c, a.period, a.uncertainty):14.3f}{hold_slack(c, 0.0, 0.0):13.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
