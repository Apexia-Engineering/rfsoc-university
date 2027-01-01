# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""From balance to common mode to second harmonic. Needs NumPy.

    python3 solution/balun.py data/wide.s3p 3500
    python3 solution/balun.py --flip
"""
import math
import sys
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB), str(LAB.parent)]
import model  # noqa: E402
import touchstone  # noqa: E402


def leg_ratio(amp_db, phase_deg):
    """The second leg over a perfect mirror image of the first, as a complex number. Perfect is 1."""
    return 10 ** (amp_db / 20) * complex(math.cos(math.radians(phase_deg)), math.sin(math.radians(phase_deg)))


def cmrr_db(amp_db, phase_deg):
    """Differential signal over common-mode signal, in dB."""
    r = leg_ratio(amp_db, phase_deg)
    return 20 * math.log10(abs(1 + r) / abs(1 - r))


def hd2_db(hd2_single, amp_db, phase_deg):
    """Second harmonic of the pair, in dBc, from that of one side alone."""
    return hd2_single + 20 * math.log10(abs(1 - leg_ratio(amp_db, phase_deg)))


def balance(s):
    """(insertion loss dB, amplitude balance dB, phase balance degrees) from a 3-port S matrix.

    Loss counts only the differential part: (S21 - S31) / sqrt(2).
    """
    differential = (s[1, 0] - s[2, 0]) / math.sqrt(2)
    r = -s[2, 0] / s[1, 0]
    return -20 * math.log10(abs(differential)), 20 * math.log10(abs(r)), math.degrees(np.angle(r))


def highpass_corner_hz(farads, source=50.0, load=50.0):
    """Where a series capacitor in one leg costs 3 dB. It sees source and load in series."""
    return 1 / (2 * math.pi * farads * (source + load))


def main(args):
    if args[:1] == ["--flip"]:
        print("second harmonic with one side alone at -35 dBc, converter halves 10 % unequal")
        for amp, ph in ((0.0, 0.0), (0.4, 0.0), (0.0, 2.7), (0.4, 2.0), (1.5, 12.0)):
            a, b = (model.hd2_dbc(amp, ph, mismatch=0.1, flip=f) for f in (False, True))
            print(f"  balun {amp:.1f} dB {ph:4.1f} deg:  as built {a:6.1f} dBc   flipped {b:6.1f} dBc")
        return
    net = touchstone.read(args[0])
    loss, amp, ph = balance(net.at(float(args[1]) * 1e6))
    print(f"{Path(args[0]).name} at {args[1]} MHz: insertion loss {loss:.2f} dB, amplitude balance {amp:+.2f} dB, phase balance {ph:+.1f} deg")
    print(f"  common-mode rejection {cmrr_db(amp, ph):.1f} dB; a -35 dBc side becomes {hd2_db(-35, amp, ph):.1f} dBc")


if __name__ == "__main__":
    main(sys.argv[1:])
