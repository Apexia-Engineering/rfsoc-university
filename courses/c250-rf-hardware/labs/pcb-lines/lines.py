#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Impedance, loss and isolation of PCB traces from closed-form formulas. Needs NumPy and SciPy.

    python3 lines.py                 widths for 50 and 100 ohms on four stack-ups
    python3 lines.py --amd           AMD's sample RFSoC stack-up, by formula and by field solver
    python3 lines.py --isolation     how fast coupling falls with spacing
    python3 lines.py --board         two traces on a two-layer board, 10 mm apart and 70 mm long

Lengths may be in any unit, as long as all of them are in the same one.

Sources: microstrip, Hammerstad and Jensen 1980. Stripline and coupled stripline of zero thickness, Cohn
1954 and 1955 (exact). Thick stripline, Wheeler 1978. tests/ compares them with published tables and with
field.py, which solves Laplace's equation and knows none of these formulas.
"""
from __future__ import annotations

import math
import sys

from scipy.optimize import brentq
from scipy.special import ellipk

C0 = 299_792_458.0


def microstrip(w, h, er):
    """(Z0, effective permittivity) of a trace of width w at height h over a plane, air above."""
    u = w / h
    a = 1 + math.log((u ** 4 + (u / 52) ** 2) / (u ** 4 + 0.432)) / 49 + math.log(1 + (u / 18.1) ** 3) / 18.7
    b = 0.564 * ((er - 0.9) / (er + 3)) ** 0.053
    ee = (er + 1) / 2 + (er - 1) / 2 * (1 + 10 / u) ** (-a * b)
    f = 6 + (2 * math.pi - 6) * math.exp(-((30.666 / u) ** 0.7528))
    return 60 * math.log(f / u + math.sqrt(1 + (2 / u) ** 2)) / math.sqrt(ee), ee


def _k_ratio(k):
    """K(k') / K(k). SciPy's ellipk takes the square of the modulus."""
    return ellipk(1 - k * k) / ellipk(k * k)


def stripline(w, b, er, t=0.0):
    """Z0 of a trace centred between two planes a distance b apart. Exact when t = 0."""
    if t == 0:
        return 30 * math.pi / math.sqrt(er) * _k_ratio(math.tanh(math.pi * w / (2 * b)))
    x = t / b
    m = 2 / (1 + 2 / 3 * x / (1 - x))
    dw = x / (math.pi * (1 - x)) * (1 - 0.5 * math.log((x / (2 - x)) ** 2 + (0.0796 * x / (w / b + 1.1 * x)) ** m))
    g = 8 / math.pi / (w / (b - t) + dw)
    return 30 / math.sqrt(er) * math.log(1 + g / 2 * (g + math.sqrt(g * g + 6.27)))


def coupled_stripline(w, s, b, er):
    """(even, odd) mode impedance of two thin traces, gap s. Differential impedance is twice the odd one."""
    near, both = math.tanh(math.pi * w / (2 * b)), math.tanh(math.pi * (w + s) / (2 * b))
    return tuple(30 * math.pi / math.sqrt(er) * _k_ratio(k) for k in (near * both, near / both))


def width_for(z0, impedance, lo=1e-3, hi=1e3):
    """The width at which impedance(width) equals z0. Impedance always falls as the trace gets wider."""
    return brentq(lambda w: impedance(w) - z0, lo, hi)


def coupling_db(zeven, zodd):
    """Near-end crosstalk of two long parallel lines at its worst frequency, in dB."""
    return 20 * math.log10((zeven - zodd) / (zeven + zodd))


def near_end_db(k_db, length_m, hz, ee):
    """Near-end crosstalk at one frequency, all ports matched. It has nulls every half wavelength."""
    k, turn = 10 ** (k_db / 20), 2 * math.pi * hz * math.sqrt(ee) / C0 * length_m
    return 20 * math.log10(abs(1j * k * math.sin(turn) / (math.sqrt(1 - k * k) * math.cos(turn) + 1j * math.sin(turn))) + 1e-9)


def amd_rule_db(s, h):
    """UG583's guide for coupling against spacing: 1 / (1 + (s/h)^2)."""
    return -20 * math.log10(1 + (s / h) ** 2)


def dielectric_loss_db(length_m, hz, er, tan_d, ee=None):
    """Loss in the board material. ee only for microstrip, where part of the field is in air."""
    fill = 1.0 if ee is None else er / ee * (ee - 1) / (er - 1)
    return 27.3 * fill * math.sqrt(ee or er) * tan_d * hz / C0 * length_m


def quarter_wave_stub_hz(length_m, er):
    """Where a dead-end via stub becomes a short circuit at the signal layer."""
    return C0 / math.sqrt(er) / (4 * length_m)


def widths():
    print("width in mm for 50 ohms, single trace")
    for name, h, er in (("FR-4, 1.5 mm, two layers", 1.5, 4.4), ("FR-4, 0.2 mm prepreg", 0.2, 4.2), ("low-loss, 0.254 mm core", 0.254, 3.48)):
        w = width_for(50, lambda w: microstrip(w, h, er)[0])
        print(f"  microstrip, {name:26s} {w:5.2f}   effective permittivity {microstrip(w, h, er)[1]:.2f}")
    for name, b, er in (("0.28 mm between planes", 0.28, 3.1), ("0.50 mm between planes", 0.50, 3.48)):
        print(f"  stripline,  {name:26s} {width_for(50, lambda w: stripline(w, b, er)):5.3f}")
    b, er = 0.28, 3.1
    for s in (0.10, 0.20, 0.40):
        w = width_for(50, lambda w: coupled_stripline(w, s, b, er)[1], hi=5)
        ze, zo = coupled_stripline(w, s, b, er)
        print(f"  100 ohm pair in the 0.28 mm stripline, gap {s:.2f}: width {w:.3f}, even mode {ze:.1f} ohms")


def amd():
    import field
    w, s, h1, h2, t = 5.8, 15.0, 5.5, 5.0, 0.6         # mils: UG583 sample stack-up, prepreg after lamination
    grid = (w, 15.2, 5.4, h2, t)                       # the same, moved onto the solver's 0.2 mil grid
    b, er = h1 + h2 + t, (3.17 * h1 + 3.08 * h2) / (h1 + h2)
    print("AMD's sample stack-up: 5.8 mil traces, 15 mil gap, 5.5 and 5.0 mil of dielectric")
    print(f"  thin traces, Cohn:      {2 * coupled_stripline(w, s, h1 + h2, er)[1]:6.1f} ohms differential")
    print(f"  one thick trace, twice: {2 * stripline(w, b, er, t):6.1f} ohms")
    for g in (None, 15.0):
        ze, zo = field.stripline_pair(*grid, 3.17, 3.08, guard_gap=g)
        print(f"  field solver, {'guards 15 mil away' if g else 'no guard traces'}: {2 * zo:6.1f} ohms differential, {ze / 2:.1f} common mode")


def isolation():
    import field
    print("worst-case near-end crosstalk between two long 50 ohm traces, dB")
    print(f"{'gap / height':>14s}{'AMD rule':>10s}{'stripline':>11s}{'two-layer FR-4':>16s}")
    b, er = 2.0, 3.1                                   # height of each dielectric = 1
    w = width_for(50, lambda w: stripline(w, b, er))
    wm = round(5 * width_for(50, lambda w: microstrip(w, 1.0, 4.4)[0])) / 5       # on the solver's grid
    for s in (2, 4, 6, 8, 10, 20):
        m = coupling_db(*field.microstrip_pair(wm, float(s), 1.0, 4.4))
        c = coupling_db(*coupled_stripline(w, s, b, er))
        print(f"{s:14d}{amd_rule_db(s, 1):10.0f}{c:11.0f}{m:16.0f}")


def board():
    import field
    ze, zo = field.microstrip_pair(1.8, 6.4, 1.0, 4.4)       # in units of the board's 1.5 mm
    k, ee = coupling_db(ze, zo), microstrip(1.8, 1.0, 4.4)[1]
    print("two 50 ohm traces on 1.5 mm FR-4, about 10 mm apart, 70 mm side by side")
    for ghz in (0.1, 0.5, 1.0, 2.0, 3.0, 3.4, 3.5, 3.6, 4.0):
        print(f"  {ghz:4.1f} GHz   isolation {-near_end_db(k, 0.070, ghz * 1e9, ee):5.1f} dB")


if __name__ == "__main__":
    {"--amd": amd, "--board": board, "--isolation": isolation}.get((sys.argv[1:] or [""])[0], widths)()
