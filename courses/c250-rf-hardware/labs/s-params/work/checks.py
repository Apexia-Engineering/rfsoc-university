# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Five questions to ask any S-parameter file. Complete the five functions. Needs NumPy.

    python3 work/checks.py data/bandpass.s2p 3750
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import touchstone  # noqa: E402


def insertion_loss_db(s21):
    """Loss is a positive number for a part that loses power. Gain comes out negative."""
    return None  # your code: 20 log10 of a voltage ratio. Mind the sign


def return_loss_db(s11):
    """Positive, and bigger is better: how far the reflection is below what you sent."""
    return None  # your code


def vswr(s11):
    """Largest over smallest voltage along the line: 1 is perfect, infinity is a short or an open."""
    return None  # your code


def max_gain(s):
    """The most power the part can give back for 1 W in, over every way of driving its ports.

    It is the largest singular value of S, squared. A passive part can never exceed 1.
    """
    return None  # your code: np.linalg.svd(s, compute_uv=False) gives the singular values


def ripple_db(rl_a, rl_b):
    """Peak-to-peak ripple when two mismatches with these return losses face each other."""
    return None  # your code: the twice-reflected wave adds to, or takes from, the direct one


def main(path, mhz):
    net = touchstone.read(path)
    s = net.at(float(mhz) * 1e6)
    print(f"{Path(path).name} at {float(mhz):.0f} MHz, {len(net.f)} points from {net.f[0] / 1e6:.0f} to {net.f[-1] / 1e6:.0f} MHz")
    print(f"  insertion loss   {insertion_loss_db(s[1, 0]):6.2f} dB   (the other way {insertion_loss_db(s[0, 1]):.2f} dB)")
    print(f"  return loss      {return_loss_db(s[0, 0]):6.1f} dB   VSWR {vswr(s[0, 0]):.2f}:1")
    worst = max(max_gain(m) for m in net.s)
    print(f"  most power out for 1 W in, anywhere in the file: {worst:.3f} W" + ("   NOT PASSIVE" if worst > 1.0 else ""))


if __name__ == "__main__":
    main(*sys.argv[1:3])
