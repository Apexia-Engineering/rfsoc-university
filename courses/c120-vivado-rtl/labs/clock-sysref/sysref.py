#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Is this SYSREF legal, and which ones are?

    python3 sysref.py --fs 4915.2 --pl 122.88 307.2 --check 7.68
    python3 sysref.py --fs 3932.16 4915.2 --pl 307.2
    python3 sysref.py --fs 4000 --pl 500 --check 5

--fs  the sample rates of all tiles that must line up, MSPS
--pl  every PL clock that samples SYSREF or moves converter samples, MHz

Rules (AMD PG269, DS926): a whole number of SYSREF periods must fit the slowest common pattern of
all those clocks, so SYSREF divides the greatest common divisor of fs/16 and of each PL clock. It
is at least 0.4 MHz and below 10 MHz, and a pulse is at least 50 ns wide.
"""
from __future__ import annotations

import argparse
import sys
from fractions import Fraction as F
from math import gcd, lcm

LOW, HIGH = F("0.4"), F(10)          # DS926, table "Analog_SYSREF Clocking Characteristics"


def common(values: list[F]) -> F:
    """Greatest common divisor of fractions."""
    out = values[0]
    for v in values[1:]:
        out = F(gcd(out.numerator, v.numerator), lcm(out.denominator, v.denominator))
    return out


def limit(fs: list[F], pl: list[F]) -> F:
    return common([f / 16 for f in fs] + pl)


def problems(sysref: F, fs: list[F], pl: list[F]) -> list[str]:
    out = []
    if sysref >= HIGH:
        out.append(f"{float(sysref):g} MHz is not below 10 MHz")
    if sysref < LOW:
        out.append(f"{float(sysref):g} MHz is below 0.4 MHz")
    for name, f in [(f"fs/16 of {float(f):g} MSPS", f / 16) for f in fs] + [(f"the PL clock {float(p):g} MHz", p) for p in pl]:
        ratio = f / sysref
        if ratio.denominator != 1:
            out.append(f"{name}: {float(f):g} / {float(sysref):g} = {float(ratio):.4f}, not a whole number")
    return out


def legal(fs: list[F], pl: list[F]) -> list[F]:
    """Every legal SYSREF, fastest first."""
    top = limit(fs, pl)
    first, last = top // HIGH + 1, top // LOW
    return [top / n for n in range(int(first), int(last) + 1)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fs", type=F, nargs="+", required=True)
    ap.add_argument("--pl", type=F, nargs="+", default=[])
    ap.add_argument("--check", type=F)
    args = ap.parse_args(argv)
    if args.check:
        bad = problems(args.check, args.fs, args.pl)
        for p in bad:
            print("problem:", p)
        if not bad:
            counts = ", ".join(f"{float(p):g} MHz: {p / args.check} clocks" for p in args.pl)
            print(f"{float(args.check):g} MHz is legal. One SYSREF period is {counts}")
        return 1 if bad else 0
    top, ok = limit(args.fs, args.pl), legal(args.fs, args.pl)
    print(f"SYSREF must divide {float(top):g} MHz")
    print(f"{len(ok)} choices from 0.4 MHz to just below 10 MHz, the fastest: " + ", ".join(f"{float(f):g}" for f in ok[:6]) + " MHz")
    return 0


if __name__ == "__main__":
    sys.exit(main())
