#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Is this SYSREF frequency legal, and if not, which rule does it break?

    python3 sysref_plan.py                                     the RFSoC 4x2 base plan, 7.68 MHz
    python3 sysref_plan.py --sysref 10                         the favourite mistake
    python3 sysref_plan.py --adc 4000 --dac 4000 --pl 500 250 --sysref 5 --vco 3000 --words 8
    python3 sysref_plan.py --list                              every legal frequency for a plan

The rules come from AMD PG269 (SYSREF Signal Requirements) and DS926 (Analog_SYSREF Clocking
Characteristics). All arithmetic is exact: frequencies are fractions, never floating point,
because "almost divides" is the same as "does not divide".
"""
from __future__ import annotations

import argparse
from fractions import Fraction as F
from functools import reduce
from math import gcd

MIN_MHZ, MAX_MHZ = F("0.4"), F(10)  # DS926: 0.4 to 10 MHz. PG269 adds: less than 10 MHz.
LMK_DIV = (8, 8191)  # LMK04828 SYSREF divider range


def mhz(x) -> F:
    """4915.2 typed on a command line becomes exactly 49152/10."""
    return F(str(x))


def fgcd(*xs: F) -> F:
    """The largest frequency that divides every argument a whole number of times."""
    return reduce(lambda a, b: F(gcd(a.numerator * b.denominator, b.numerator * a.denominator), a.denominator * b.denominator), xs)


def check(sysref, adc, dac=None, pl=(), vco=None) -> list[str]:
    """Return every rule this SYSREF breaks. An empty list means it is legal."""
    s, adc, dac = mhz(sysref), mhz(adc), mhz(dac if dac is not None else adc)
    bad = []
    if s >= MAX_MHZ:
        bad.append(f"{float(s):g} MHz is not below 10 MHz")
    if s < MIN_MHZ:
        bad.append(f"{float(s):g} MHz is below the 0.4 MHz minimum")
    top = fgcd(adc / 16, dac / 16)
    if (top / s).denominator != 1:
        bad.append(f"does not divide GCD(ADC/16, DAC/16) = {float(top):g} MHz: {float(top):g} / {float(s):g} = {float(top / s):.4f}")
    for c in map(mhz, pl):
        if (c / s).denominator != 1:
            bad.append(f"does not divide the {float(c):g} MHz PL clock: {float(c):g} / {float(s):g} = {float(c / s):.4f}")
    if vco is not None:
        d = mhz(vco) / s
        if d.denominator != 1 or not LMK_DIV[0] <= d <= LMK_DIV[1]:
            bad.append(f"the clock chip cannot make it: {float(mhz(vco)):g} / {float(s):g} = {float(d):.4f}")
    return bad


def legal(adc, dac=None, pl=(), vco=None) -> list[F]:
    """Every legal SYSREF for the plan, fastest first."""
    adc, dac = mhz(adc), mhz(dac if dac is not None else adc)
    top = fgcd(adc / 16, dac / 16, *map(mhz, pl))
    found, n = [], 1
    while top / n >= MIN_MHZ:
        if not check(top / n, adc, dac, pl, vco):
            found.append(top / n)
        n += 1
    return found


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--adc", default="4915.2", help="ADC sample rate, MSPS")
    ap.add_argument("--dac", help="DAC sample rate, MSPS (default: same as the ADC)")
    ap.add_argument("--pl", nargs="*", default=["122.88", "307.2"], help="every PL clock that samples SYSREF, MHz")
    ap.add_argument("--vco", default=None, help="clock chip VCO, MHz, to check its SYSREF divider too")
    ap.add_argument("--words", type=int, default=16, help="sample clocks per AXI4-Stream clock")
    ap.add_argument("--sysref", default="7.68", help="the SYSREF to check, MHz")
    ap.add_argument("--list", action="store_true", help="list every legal SYSREF")
    a = ap.parse_args(argv)
    dac = a.dac or a.adc
    print(f"ADC {float(mhz(a.adc)):g} MSPS, DAC {float(mhz(dac)):g} MSPS, PL clocks {', '.join(f'{float(mhz(p)):g}' for p in a.pl)} MHz")
    options = legal(a.adc, dac, a.pl, a.vco)
    if a.list:
        for s in options:
            print(f"  {float(s):9.5f} MHz   {mhz(a.adc) / s} ADC clocks")
        print(f"{len(options)} legal frequencies")
        return 0
    bad = check(a.sysref, a.adc, dac, a.pl, a.vco)
    s = mhz(a.sysref)
    if bad:
        print(f"SYSREF {float(s):g} MHz: NOT LEGAL")
        for b in bad:
            print(f"  - {b}")
        if options:
            print(f"  fastest legal: {', '.join(f'{float(o):g}' for o in options[:4])} MHz")
        return 1
    period = mhz(a.adc) / s
    print(f"SYSREF {float(s):g} MHz: legal")
    print(f"  period {float(1000 / s):.3f} ns = {period} ADC sample clocks = {float(period / a.words):g} AXI4-Stream clocks of {a.words}")
    if a.vco:
        print(f"  clock chip divider {mhz(a.vco) / s}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
