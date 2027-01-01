# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Plan an UltraScale+ MMCM by hand: what can it make, and is a setting legal?

    python mmcm.py 200 307.2                 settings that turn 200 MHz into 307.2 MHz
    python mmcm.py 200 307.2 --grade -1      for the slower speed grade
    python mmcm.py --check 200 24 5 3.125    is M = 24, D = 5, O = 3.125 legal for 200 MHz in?
    python mmcm.py --uncertainty 0.145 0     clock uncertainty for 145 ps of jitter and no phase error

The limits are from DS926 (Zynq UltraScale+ RFSoC), 0.85 V, and UG572.
"""
from __future__ import annotations

import argparse
import math
import sys

GRADES = {
    "-1": {"fin": (10, 800), "pfd": (10, 450), "vco": (800, 1600), "fout": (6.25, 667)},
    "-2": {"fin": (10, 933), "pfd": (10, 500), "vco": (800, 1600), "fout": (6.25, 775)},
}
M_RANGE, D_RANGE, O_RANGE, STEP = (2.0, 128.0), (1, 106), (2.0, 128.0), 0.125
TSJ = math.hypot(0.050, 0.050)      # UG835: 50 ps of system jitter on each of two clocks, in ns


def check(fin: float, m: float, d: int, o: float, grade: str = "-2") -> list[str]:
    """Everything that is wrong with a setting, or an empty list."""
    lim, bad = GRADES[grade], []
    pfd = fin / d
    vco = pfd * m
    for name, value, (lo, hi) in (("input", fin, lim["fin"]), ("phase detector", pfd, lim["pfd"]),
                                  ("VCO", vco, lim["vco"]), ("output", vco / o, lim["fout"])):
        if not lo - 1e-9 <= value <= hi + 1e-9:
            bad.append(f"{name} {value:.3f} MHz is outside {lo} to {hi} MHz")
    for name, value, (lo, hi) in (("M", m, M_RANGE), ("O", o, O_RANGE)):
        if not lo <= value <= hi or abs(value / STEP - round(value / STEP)) > 1e-9:
            bad.append(f"{name} = {value} must be {lo:g} to {hi:g} in steps of {STEP}")
    if d != int(d) or not D_RANGE[0] <= d <= D_RANGE[1]:
        bad.append(f"D = {d} must be a whole number from {D_RANGE[0]} to {D_RANGE[1]}")
    return bad


def search(fin: float, fout: float, grade: str = "-2", count: int = 5) -> list[dict]:
    """The best legal settings: smallest error, then fastest phase detector, then fastest VCO."""
    lim, found = GRADES[grade], []
    for d in range(1, D_RANGE[1] + 1):
        pfd = fin / d
        if not lim["pfd"][0] <= pfd <= lim["pfd"][1]:
            continue
        for k in range(int(M_RANGE[0] / STEP), int(M_RANGE[1] / STEP) + 1):
            vco = pfd * k * STEP
            if not lim["vco"][0] <= vco <= lim["vco"][1]:
                continue
            o = round(vco / fout / STEP) * STEP
            if not O_RANGE[0] <= o <= O_RANGE[1]:
                continue
            ppm = (vco / o / fout - 1) * 1e6
            found.append({"m": k * STEP, "d": d, "o": o, "pfd": pfd, "vco": vco, "fout": vco / o, "ppm": ppm})
    found.sort(key=lambda r: (round(abs(r["ppm"]), 3), -r["pfd"], -r["vco"]))
    return found[:count]


def uncertainty(jitter: float = 0.0, phase_error: float = 0.0, tsj: float = TSJ) -> float:
    """Clock uncertainty in ns, the way the numbers in UG949 combine.

    System jitter and the MMCM's own jitter add as a root of squares, half of the
    peak-to-peak total counts, and phase error between two outputs adds in full.
    """
    return math.hypot(tsj, jitter) / 2 + phase_error


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("fin", nargs="?", type=float, help="input clock in MHz")
    ap.add_argument("fout", nargs="?", type=float, help="output clock in MHz")
    ap.add_argument("--grade", choices=GRADES, default="-2", help="the RFSoC 4x2 has a -2 part")
    ap.add_argument("--check", nargs=4, type=float, metavar=("FIN", "M", "D", "O"))
    ap.add_argument("--uncertainty", nargs=2, type=float, metavar=("JITTER_NS", "PHASE_ERROR_NS"))
    # "--grade -1" looks like a negative number to argparse; join the two words.
    argv = sys.argv[1:]
    for i, a in enumerate(argv[:-1]):
        if a == "--grade":
            argv[i:i + 2] = [f"--grade={argv[i + 1]}"]
            break
    a = ap.parse_args(argv)
    if a.uncertainty:
        u = uncertainty(*a.uncertainty)
        print(f"clock uncertainty {u:.3f} ns")
        return 0
    if a.check:
        fin, m, d, o = a.check
        print(f"phase detector {fin / d:.3f} MHz, VCO {fin * m / d:.3f} MHz, output {fin * m / d / o:.6f} MHz")
        bad = check(fin, m, d, o, a.grade)
        print("\n".join(bad) if bad else f"legal in the {a.grade} speed grade")
        return 1 if bad else 0
    if a.fin is None or a.fout is None:
        ap.error("give an input and an output frequency in MHz")
    rows = search(a.fin, a.fout, a.grade)
    if not rows:
        print("no legal setting")
        return 1
    print(f"{a.fin:g} MHz to {a.fout:g} MHz, {a.grade} speed grade")
    print("      M    D       O   detector(MHz)   VCO(MHz)   output(MHz)   error(ppm)")
    for r in rows:
        print(f"{r['m']:7.3f} {r['d']:4d} {r['o']:7.3f} {r['pfd']:15.3f} {r['vco']:10.3f} {r['fout']:13.6f} {r['ppm']:12.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
