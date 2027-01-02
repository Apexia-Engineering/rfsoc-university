#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""E1 module 1: one experiment on a simulated qubit, one shot at a time.

    python3 shot_by_shot.py                  a quarter turn: ground and excited are equally likely
    python3 shot_by_shot.py --turns 0.5      half a turn: a pi pulse
    python3 shot_by_shot.py --relax 20       do not wait for the qubit to settle between shots
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from simboard import experiments as ex  # noqa: E402
from simboard import judge  # noqa: E402
from simboard.chip import Bench, Qubit  # noqa: E402


def answers(turns: float, shots: int, relax: float = 300.0, seed: int = 1) -> tuple[np.ndarray, np.ndarray]:
    """(I + jQ of each shot, 0 or 1 for each shot). The threshold comes from two calibration runs first."""
    q = Qubit()
    bench = Bench(q, seed=seed)
    full = ex.pi_gain(q)
    idle, flipped = (ex.singles(bench, ex.shot(q, g), 2000) for g in (0.0, full))
    cal = judge.calibrate_readout(idle, flipped)
    iq = ex.singles(bench, ex.shot(q, 2 * turns * full, relax=relax), shots)
    return iq, (np.real(iq * np.exp(1j * cal.angle)) > cal.threshold).astype(int)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--turns", type=float, default=0.25, help="how far the pulse turns the qubit; 0.5 is a pi pulse")
    ap.add_argument("--relax", type=float, default=300.0, help="us to wait after each shot")
    args = ap.parse_args()
    iq, bits = answers(args.turns, 10000, args.relax)
    print("first five readouts, in ADC units: " + "  ".join(f"{v.real:5.1f}{v.imag:+5.1f}j" for v in iq[:5]))
    print("first 40 answers: " + "".join(map(str, bits[:40])))
    print("\n  shots   fraction excited   expected scatter")
    for n in (10, 100, 1000, 10000):
        p = bits[:n].mean()
        print(f"{n:7d}   {p:12.3f}       +- {np.sqrt(max(p * (1 - p), 1 / n / 4) / n):.3f}")


if __name__ == "__main__":
    main()
