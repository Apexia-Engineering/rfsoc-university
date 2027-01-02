#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Judge a routed build before it goes near a board.

    python signoff.py signoff.txt --board xczu48dr-ffvg1517-2-e
    python signoff.py examples/*.txt

signoff.txt holds one fact per line, as scripts/signoff.tcl writes it in Vivado.
The files in examples/ are made up to show each kind of trouble. STOP means do not
load it. LOOK means a person must read the named report before anyone does.
"""
from __future__ import annotations

import argparse
from pathlib import Path


def read(text: str) -> dict[str, str]:
    facts = {}
    for line in text.splitlines():
        if line.strip() and not line.startswith("#"):
            key, _, value = line.strip().partition(" ")
            facts[key] = value.strip()
    return facts


def judge(f: dict[str, str], board: str = "") -> list[tuple[str, str]]:
    """(STOP or LOOK, why) for everything that is wrong or odd. Order: what makes the other numbers worthless comes first."""
    out: list[tuple[str, str]] = []

    def count(key: str) -> int:
        return int(f.get(key, 0))

    wanted, got = float(f["clock_wanted_ns"]), float(f["clock_constrained_ns"])
    if count("no_clock"):
        out.append(("STOP", f"{count('no_clock')} registers have no clock, so nothing behind them was timed and WNS does not cover them"))
    if got > wanted * 1.001:
        out.append(("STOP", f"the clock is constrained at {got:g} ns and you meant {wanted:g} ns: the design was timed for a slower clock"))
    if count("unconstrained_internal_endpoints"):
        out.append(("STOP", f"{count('unconstrained_internal_endpoints')} endpoints have no requirement"))
    grade = lambda p: p.split("-")[2] if p.count("-") >= 2 else ""      # noqa: E731
    if board and grade(f["part"]) > grade(board):
        out.append(("STOP", f"timed for speed grade -{grade(f['part'])} and the board has -{grade(board)}"))
    if f["whs"] == "none" or f["wns"] == "none":
        out.append(("STOP", "no timing path was found at all: an exception or a missing clock has removed every one"))
    else:
        wns, whs = float(f["wns"]), float(f["whs"])
        if whs < 0:
            out.append(("STOP", f"hold fails by {-whs:.3f} ns: no clock is slow enough to save it"))
        if wns < 0:
            out.append(("STOP", f"setup fails by {-wns:.3f} ns: it may run at {1000 / (got - wns):.1f} MHz instead of {1000 / got:.1f} MHz, in the lab only"))
        elif wns > 0.6 * got and got < 10:
            out.append(("LOOK", f"WNS is {100 * wns / got:.0f} % of the period: read exceptions.rpt, real logic is rarely that quick"))
        if f.get("constraints_met") == "0" and wns >= 0 and whs >= 0:
            out.append(("STOP", "setup and hold pass, yet the report says constraints are not met: look at pulse width"))
    if count("bus_skew_violations"):            # report_timing_summary never mentions these
        n = count("bus_skew_violations")
        out.append(("STOP", f"{n} bus skew limit{'s' if n > 1 else ''} missed, and the timing summary does not show it: see bus_skew.rpt"))
    if count("cdc_critical"):
        out.append(("STOP", f"{count('cdc_critical')} critical clock crossings in cdc.rpt"))
    if count("methodology_critical"):
        out.append(("STOP", f"{count('methodology_critical')} critical warnings in methodology.rpt"))
    for key, what in (("no_input_delay", "inputs"), ("no_output_delay", "outputs")):
        if count(key):
            out.append(("LOOK", f"{count(key)} {what} have no delay constraint: fine for a button or an LED, not for a data bus"))
    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("files", type=Path, nargs="+")
    p.add_argument("--board", default="", help="the part on your board, as printed on the chip")
    a = p.parse_args()
    stop = False
    for path in a.files:
        found = judge(read(path.read_text(encoding="utf-8")), a.board)
        print(f"{path.name}: {'nothing found' if not found else ''}".rstrip())
        for level, why in found:
            print(f"  {level}  {why}")
        stop |= any(level == "STOP" for level, _ in found)
    return 1 if stop else 0


if __name__ == "__main__":
    raise SystemExit(main())
