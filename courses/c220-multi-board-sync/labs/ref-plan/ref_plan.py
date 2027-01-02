#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""220 module 1: does a clock plan bring two boards up the same way every time?

    python3 ref_plan.py                 the three plans in the lesson
    python3 ref_plan.py --ref 10 --sysref 7.68
    python3 ref_plan.py --boot mts      switch two boards on twelve times

All frequencies are in MHz. The program starts every divider at a random count, as real
dividers do, and works out where the edges land. Fractions keep the arithmetic exact.
It assumes that one SYNC has lined up the LMK04828's own output dividers with each other.
"""
from __future__ import annotations

import argparse
import random
from dataclasses import dataclass
from fractions import Fraction as F
from math import gcd


def mhz(x) -> F:
    """A frequency typed as 7.68 becomes exactly 768/100."""
    return F(str(x))


def fgcd(a: F, b: F) -> F:
    """Greatest common divisor of two frequencies, which need not be whole numbers."""
    a, b = F(a), F(b)
    return F(gcd(a.numerator * b.denominator, b.numerator * a.denominator), a.denominator * b.denominator)


def alignments(f_ref, f_out) -> int:
    """How many ways a zero-delay PLL can line f_out up with f_ref. One is what you want."""
    f_ref = mhz(f_ref)
    return int(f_ref / fgcd(f_ref, mhz(f_out)))


@dataclass
class Plan:
    """One board: reference -> LMK04828 (PLL1, VCXO, PLL2, SYSREF divider) -> LMX2594 -> sample clock."""

    name: str
    ref: F                      # what the cable carries
    r1: int                     # PLL1 reference divider
    vcxo: F
    r2: int                     # PLL2 reference divider
    vco: F
    sysref_div: int
    lmx_in_div: int             # LMK divider that feeds the LMX2594
    lmx_vco: F
    lmx_div: int                # LMX2594 output divider
    zero_delay: bool            # PLL1 feedback taken from SYSREF
    lmx_sync: bool = False      # LMX2594 phase sync mode
    fs: F = F(4000)             # converter sample rate

    @property
    def sysref(self) -> F:
        return self.vco / self.sysref_div

    def boot(self, rng: random.Random) -> tuple[F, F]:
        """Power up once. Returns (SYSREF edge, sample clock edge) in microseconds after a
        reference edge, each reduced to less than one period of its own clock."""
        # PLL1's R divider starts on any of r1 reference edges. The loop lines its feedback up with that edge.
        t = rng.randrange(self.r1) / self.ref
        if self.zero_delay:
            sysref = t                                          # the fed-back clock is SYSREF itself
        else:
            t += rng.randrange(self.r2) / self.vcxo             # PLL2's R divider picks a VCXO edge
            sysref = t + rng.randrange(self.sysref_div) / self.vco
        # One SYNC at start-up lines all the LMK's dividers up with SYSREF, so the LMX2594's input follows it.
        f_in = self.vco / self.lmx_in_div
        # The LMX2594's own VCO is a whole multiple of its input here, so only its output divider is loose.
        assert (self.lmx_vco / f_in).denominator == 1
        slip = 0 if self.lmx_sync else rng.randrange(self.lmx_div)
        rf = sysref + slip / self.lmx_vco
        return sysref % (1 / self.sysref), rf % (1 / self.fs)


PLANS = {
    # Read from PYNQ's LMK04828_245.76.txt and LMX2594_491.52.txt. Register 0x13F = 0x02: no zero delay.
    "pynq": Plan("PYNQ base overlay, 10 MHz reference", mhz(10), 125, mhz(160), 25, mhz(2457.6), 320, 10,
                 mhz(7864.32), 16, zero_delay=False, fs=mhz(4915.2)),
    # Read from LMK04828_500.0.txt and LMX2594_4000.0.txt (the MTS example). 0x13F = 0x0D: zero delay on SYSREF.
    "mts": Plan("MTS example, 10 MHz reference", mhz(10), 2, mhz(160), 32, mhz(3000), 600, 6,
                mhz(8000), 2, zero_delay=True),
    # The same plan after two changes: distribute 5 MHz, and turn the LMX2594's phase sync on.
    "fixed": Plan("MTS example, 5 MHz reference, LMX phase sync on", mhz(5), 1, mhz(160), 32, mhz(3000), 600, 6,
                  mhz(8000), 2, zero_delay=True, lmx_sync=True),
}


def positions(plan: Plan) -> tuple[int, int]:
    """How many different SYSREF and sample clock positions the plan can come up in.

    Each loose divider adds a whole number of its own input periods. Together they can reach every
    multiple of the greatest common divisor of those periods, within one period of the output."""
    def reach(steps: list[F], period: F) -> int:
        grid = period
        for s in steps:
            grid = fgcd(grid, s)
        return int(period / grid)

    steps = [1 / plan.ref] if plan.r1 > 1 else []
    if not plan.zero_delay:
        steps += [1 / plan.vcxo, 1 / plan.vco]
    n_sysref = reach(steps, 1 / plan.sysref)
    if not plan.lmx_sync and plan.lmx_div > 1:
        steps = steps + [1 / plan.lmx_vco]
    return n_sysref, reach(steps, 1 / plan.fs)


def spread(plan: Plan, n: int = 2000, seed: int = 1) -> tuple[int, int]:
    """The same count by brute force: power up n times and look."""
    rng = random.Random(seed)
    boots = [plan.boot(rng) for _ in range(n)]
    return len({s for s, _ in boots}), len({c for _, c in boots})


def two_boards(plan: Plan, n: int, rf, seed: int = 4) -> list[tuple[float, float]]:
    """Switch two boards on n times. Returns (SYSREF offset in ns, phase at rf in degrees) each time."""
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        (sa, ca), (sb, cb) = plan.boot(rng), plan.boot(rng)
        half = 1 / plan.sysref / 2
        ds = (sb - sa + half) % (1 / plan.sysref) - half
        phase = 360 * mhz(rf) * (cb - ca)
        out.append((float(ds) * 1e3, float((phase + 180) % 360 - 180)))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ref", type=str, help="reference on the cable, MHz")
    ap.add_argument("--sysref", type=str, help="SYSREF fed back to the PLL, MHz")
    ap.add_argument("--boot", choices=sorted(PLANS), help="switch two boards on this many times")
    ap.add_argument("-n", type=int, default=12)
    ap.add_argument("--rf", type=str, default="1000", help="tone for the phase column, MHz")
    a = ap.parse_args()
    if a.ref and a.sysref:
        n = alignments(a.ref, a.sysref)
        print(f"{a.ref} MHz reference, {a.sysref} MHz SYSREF in the feedback: {n} possible alignment{'s' * (n > 1)}")
        if n > 1:
            print(f"  steps of {float(1 / mhz(a.sysref) / n) * 1e3:.3f} ns. Use a reference that divides {a.sysref} MHz.")
        return 0
    if a.boot:
        plan = PLANS[a.boot]
        print(f"{plan.name}: board B against board A, {a.rf} MHz")
        for i, (ds, ph) in enumerate(two_boards(plan, a.n, a.rf), 1):
            print(f"  power-up {i:2d}   SYSREF {ds:8.1f} ns   phase {ph:7.1f} deg")
        return 0
    print(f"{'plan':48s} {'SYSREF':>9s} {'positions':>10s} {'sample clock':>13s}")
    for p in PLANS.values():
        s, c = positions(p)
        print(f"{p.name:48s} {float(p.sysref):5.2f} MHz {s:10d} {c:13d}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
