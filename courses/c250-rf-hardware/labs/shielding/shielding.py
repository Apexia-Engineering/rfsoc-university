#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Shielding of a metal box with openings. Needs NumPy.

    python3 shielding.py                       the rules of thumb, for a 100 mm seam and for holes
    python3 shielding.py --box 300 120 300 100 5     width, height, depth, slot length, slot height in mm

box_shielding() is the model of Robinson et al., IEEE Trans. EMC 40(3), 1998, equations 1 to 7 and 9 to 10:
the slot is a shorted line, the box a shorted waveguide. They checked it against measurements. It includes
what the rules of thumb leave out: the box resonates, and then the field inside is stronger than outside.
"""
from __future__ import annotations

import math
import sys

import numpy as np

C0 = 299_792_458.0
ETA0 = 376.730


def slot_rule_db(length_m, hz, count=1):
    """20 log10(wavelength / 2L), less 10 log10(n) for n equal slots close together. Zero at half a wavelength."""
    return max(0.0, 20 * math.log10(C0 / hz / (2 * length_m)) - 10 * math.log10(count))


def tube_db(depth_m, width_m, hz, round_hole=False):
    """Loss through a hole that is deep: a waveguide below its cutoff. 27 dB per width of depth, 32 if round."""
    cutoff = (1.8412 * C0 / (math.pi * width_m)) if round_hole else C0 / (2 * width_m)
    if hz >= cutoff:
        return 0.0
    return 8.686 * 2 * math.pi * cutoff / C0 * math.sqrt(1 - (hz / cutoff) ** 2) * depth_m


def box_resonance_hz(a, b, d, er=1.0):
    """Lowest resonance of an empty box: its two largest sides decide."""
    x, y = sorted((a, b, d))[1:]
    return C0 / (2 * math.sqrt(er)) * math.hypot(1 / x, 1 / y)


def box_shielding(f, a, b, d, slot_l, slot_w, p=None, t=1.5e-3, loss=0.0):
    """Electric shielding in dB at distance p behind the slot (default: the middle). Negative: amplification.

    a wide, b high, d deep, slot_l along a. loss is the paper's zeta: 0 is an empty box of perfect metal.
    """
    f = np.asarray(f, float)
    p = d / 2 if p is None else p
    k0 = 2 * np.pi * f / C0
    we = slot_w - 5 * t / (4 * np.pi) * (1 + np.log(4 * np.pi * slot_w / t))
    q = (1 - (we / b) ** 2) ** 0.25
    z_slot = 120 * np.pi ** 2 / np.log(2 * (1 + q) / (1 - q))
    zap = 0.5 * slot_l / a * 1j * z_slot * np.tan(k0 * slot_l / 2)
    root = np.sqrt(1 - (np.pi / (k0 * a)) ** 2 + 0j)
    zg, kg = ETA0 / root * (1 + loss - 1j * loss), k0 * root * (1 + loss - 1j * loss)
    v1, z1 = zap / (ETA0 + zap), ETA0 * zap / (ETA0 + zap)
    v2 = v1 / (np.cos(kg * p) + 1j * z1 / zg * np.sin(kg * p))
    z2 = (z1 + 1j * zg * np.tan(kg * p)) / (1 + 1j * z1 / zg * np.tan(kg * p))
    z3 = 1j * zg * np.tan(kg * (d - p))
    return -20 * np.log10(np.abs(2 * v2 * z3 / (z2 + z3)))


def main(args):
    if args[:1] == ["--box"]:
        a, b, d, l, w = (float(x) / 1000 for x in args[1:6])
        print(f"first resonance of the empty box: {box_resonance_hz(a, b, d) / 1e6:.0f} MHz")
        print("   MHz    slot rule   box model, lossy contents")
        for mhz in (50, 100, 200, 400, 600, 700, 800, 1000):
            print(f"{mhz:6d}{slot_rule_db(l, mhz * 1e6):10.1f} dB{float(box_shielding(mhz * 1e6, a, b, d, l, w, loss=0.01)):12.1f} dB")
        return
    print("one seam, 100 mm between screws, by the slot rule")
    for ghz in (0.1, 0.5, 1.0, 1.5):
        print(f"  {ghz:4.1f} GHz  {slot_rule_db(0.1, ghz * 1e9):5.1f} dB")
    print("seam length for 20 dB at the frequency of interest: a twentieth of a wavelength")
    for ghz in (1.0, 3.0, 6.0):
        print(f"  {ghz:4.1f} GHz  {C0 / ghz / 1e9 / 20 * 1000:5.1f} mm")
    print("a hole 5 mm wide at 6 GHz")
    print(f"  in thin sheet, slot rule        {slot_rule_db(5e-3, 6e9):5.1f} dB")
    print(f"  as a round tube 15 mm deep      {tube_db(15e-3, 5e-3, 6e9, True):5.1f} dB more")


if __name__ == "__main__":
    main(sys.argv[1:])
