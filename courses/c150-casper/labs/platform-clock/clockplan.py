#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Which fabric clock will a CASPER platform block really give you?

    python3 clockplan.py 250                         ask for 250 MHz from the 4x2's 122.88 MHz
    python3 clockplan.py 250 --pl 125                the same from another input clock
    python3 clockplan.py --rate 3932.16 --decimate 2 --per-clock 8     the clock that a converter setting needs

The MMCM multiplies the clock that arrives (by M / DD) and divides the result (by D). CASPER's Python
tries whole numbers only, with even M, and takes the nearest result. It does not tell you when the
nearest one is not the one you asked for. This script searches the same numbers, and does tell you.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass

VCO_MHZ = (800.0, 1600.0)       # the oscillator's range that the RFSoC platform blocks allow


@dataclass(frozen=True)
class Plan:
    asked: float
    got: float
    multiply: int
    pre_divide: int
    divide: int
    vco: float

    @property
    def error_percent(self) -> float:
        return (self.got / self.asked - 1) * 100

    @property
    def exact(self) -> bool:
        return abs(self.got - self.asked) < 1e-6 * self.asked


def plan(pl_mhz: float, asked: float) -> Plan:
    """The nearest clock with M even from 8 to 64, DD from 1 (5 above 315 MHz) to 80, and D from 2 to 127."""
    best = None
    for m in range(8, 65, 2):
        for d in range(2, 128):
            for dd in range(5 if pl_mhz >= 315 else 1, 81):
                vco = pl_mhz * m / dd
                if VCO_MHZ[0] < vco < VCO_MHZ[1]:
                    got = vco / d
                    if best is None or abs(got - asked) < abs(best.got - asked) - 1e-9:
                        best = Plan(asked, got, m, dd, d, vco)
    if best is None:
        raise ValueError(f"{pl_mhz} MHz cannot drive this MMCM")
    return best


def stream_clock(rate_msps: float, decimate: int, per_clock: int) -> float:
    """The clock at which a converter hands over its samples. The platform block must ask for exactly this."""
    return rate_msps / decimate / per_clock


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("asked", type=float, nargs="?", help="User IP Clock Rate, MHz")
    ap.add_argument("--pl", type=float, default=122.88, help="RFPLL PL Clock Rate, MHz")
    ap.add_argument("--rate", type=float, help="converter sample rate, MSPS")
    ap.add_argument("--decimate", type=int, default=1)
    ap.add_argument("--per-clock", type=int, default=8, help="samples in each clock (complex samples count once)")
    args = ap.parse_args()
    asked = args.asked or (stream_clock(args.rate, args.decimate, args.per_clock) if args.rate else None)
    if asked is None:
        ap.error("give a clock, or --rate")
    p = plan(args.pl, asked)
    print(f"asked   {p.asked:g} MHz from {args.pl:g} MHz")
    print(f"gets    {p.got:.3f} MHz   (x {p.multiply} / {p.pre_divide} = {p.vco:.2f} MHz oscillator, / {p.divide})")
    print("exact" if p.exact else f"NOT the clock you asked for: {p.error_percent:+.2f} %")
    return 0 if p.exact else 1


if __name__ == "__main__":
    raise SystemExit(main())
