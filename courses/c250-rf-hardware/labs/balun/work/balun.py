# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""From balance to common mode to second harmonic. Complete the five functions. Needs NumPy.

    python3 work/balun.py data/wide.s3p 3500
    python3 work/balun.py --flip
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
    return None  # your code


def cmrr_db(amp_db, phase_deg):
    """Differential signal over common-mode signal, in dB."""
    return None  # your code: the legs' difference over their sum. What is each, in terms of r?


def hd2_db(hd2_single, amp_db, phase_deg):
    """Second harmonic of the pair, in dBc, from that of one side alone."""
    return None  # your code: the lesson derives it in four lines


def balance(s):
    """(insertion loss dB, amplitude balance dB, phase balance degrees) from a 3-port S matrix.

    Loss counts only the differential part: (S21 - S31) / sqrt(2).
    """
    return None, None, None  # your code: s[1, 0] is S21, s[2, 0] is S31. Mind the sign of a perfect mirror


def highpass_corner_hz(farads, source=50.0, load=50.0):
    """Where a series capacitor in one leg costs 3 dB. It sees source and load in series."""
    return None  # your code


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
