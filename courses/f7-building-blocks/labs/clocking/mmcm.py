# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Find MMCM settings for a clock, or check settings somebody gives you.

    python3 mmcm.py 300 310                       in MHz: best settings first
    python3 mmcm.py 122.88 307.2 --grade 1        for a slower -1 part
    python3 mmcm.py 300 310 --check 120.125 30 3.875      M, D and O from a Clocking Wizard

    f_vco = f_in * M / D        f_out = f_vco / O

The limits are those of the Zynq UltraScale+ RFSoC's MMCME4 (DS926, VCCINT 0.85 V) and the allowed
M, D and O of the primitive (UG572). Only CLKOUT0 has a fractional O, and only from 2 upwards; the
others divide by whole numbers.
"""
from __future__ import annotations

import argparse
from fractions import Fraction

VCO = (800, 1600)
PFD_MIN = 10
PFD_MAX = {1: 450, 2: 500}
IN_MAX = {1: 800, 2: 933}
OUT_MAX = {1: 667, 2: 775}


def problems(f_in: Fraction, m: Fraction, d: int, o: Fraction, grade: int = 2) -> list[str]:
    """Every limit these settings break."""
    bad = []
    pfd, vco = f_in / d, f_in * m / d
    if not 10 <= f_in <= IN_MAX[grade]:
        bad.append(f"input {float(f_in):g} MHz is outside 10 to {IN_MAX[grade]} MHz")
    if not (2 <= m <= 128 and 1 <= d <= 106 and 1 <= o <= 128):
        bad.append("M must be 2 to 128, D 1 to 106, O 1 to 128")
    if m * 8 % 1 or o * 8 % 1:
        bad.append("M and O move in steps of 1/8")
    if 1 < o < 2:
        bad.append("between 1 and 2 there is no O: fractions start at 2")
    if not PFD_MIN <= pfd <= PFD_MAX[grade]:
        bad.append(f"phase detector at {float(pfd):.3f} MHz is outside {PFD_MIN} to {PFD_MAX[grade]} MHz")
    if not VCO[0] <= vco <= VCO[1]:
        bad.append(f"VCO at {float(vco):.3f} MHz is outside {VCO[0]} to {VCO[1]} MHz")
    if vco / o > OUT_MAX[grade]:
        bad.append(f"output {float(vco / o):.3f} MHz is above the clock buffers' {OUT_MAX[grade]} MHz")
    return bad


def solve(f_in: Fraction, f_out: Fraction, grade: int = 2, whole_o: bool = False) -> list[tuple]:
    """(error in ppm, D, M, O), best first: smallest error, then smallest D, then the fastest VCO.

    A small D keeps the phase detector fast, which lets the loop track the input more closely and
    gives less jitter on the output.
    """
    found = []
    for d in range(1, 107):
        if f_in / d < PFD_MIN:
            break
        if f_in / d > PFD_MAX[grade]:
            continue
        lo = max(16, int(VCO[0] * d / f_in * 8))
        for m8 in range(lo, min(1024, int(VCO[1] * d / f_in * 8)) + 1):
            m = Fraction(m8, 8)
            vco = f_in * m / d
            if not VCO[0] <= vco <= VCO[1]:
                continue
            step = 1 if whole_o else 8
            o = Fraction(round(vco / f_out * step), step)
            if not 1 <= o <= 128 or 1 < o < 2 or vco / o > OUT_MAX[grade]:
                continue
            found.append((abs(vco / o / f_out - 1) * 1_000_000, d, m, o, vco))
    found.sort(key=lambda s: (s[0], s[1], -s[4]))
    return [s[:4] for s in found]


def line(f_in: Fraction, m: Fraction, d: int, o: Fraction) -> str:
    vco = f_in * m / d
    return (f"D = {d}, M = {float(m):g}, O = {float(o):g}: phase detector {float(f_in / d):g} MHz, "
            f"VCO {float(vco):g} MHz, output {float(vco / o):.6f} MHz")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("f_in", type=Fraction, help="input clock, MHz")
    ap.add_argument("f_out", type=Fraction, help="wanted output clock, MHz")
    ap.add_argument("--grade", type=int, choices=[1, 2], default=2)
    ap.add_argument("--whole", action="store_true", help="whole-number O, as on CLKOUT1 to CLKOUT6")
    ap.add_argument("--check", nargs=3, type=Fraction, metavar=("M", "D", "O"), help="check these settings instead")
    args = ap.parse_args()
    if args.check:
        m, d, o = args.check
        print(line(args.f_in, m, int(d), o))
        bad = problems(args.f_in, m, int(d), o, args.grade)
        print("\n".join(f"  broken: {b}" for b in bad) if bad else "  every limit is met")
        return
    options = solve(args.f_in, args.f_out, args.grade, args.whole)
    if not options:
        print("no settings reach that frequency")
    for err, d, m, o in options[:3]:
        print(f"{line(args.f_in, m, d, o)}, error {float(err):.1f} ppm")


if __name__ == "__main__":
    main()
