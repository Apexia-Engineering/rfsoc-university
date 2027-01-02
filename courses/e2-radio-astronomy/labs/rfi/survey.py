#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Simulated spectra with interference, and what each way of flagging makes of them.

    python3 survey.py            five kinds of interference and a spectral line
    python3 survey.py --alarms   false alarms on clean noise, counted
    python3 survey.py --bias     flag clean noise in three ways and look at the average that is left

A channel's output in one frame is complex Gaussian noise of power 1, plus the interference. We add up
|X|^2 and |X|^4 over M frames to make one dump, as the FPGA does.
"""
import argparse
import os
import sys
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent))
import e2lab  # noqa: E402

os.environ.setdefault("E2_SRC", "work")

CHANNELS, DUMPS, M = 256, 200, 1024
LINE = slice(200, 211)                                  # a spectral line: more noise, and nothing else
INTERFERENCE = {                                        # channel: (what it is, share of the time, power when on)
    40: ("steady carrier", 1.0, 1.0),
    60: ("weak steady carrier", 1.0, 0.2),
    90: ("short bursts, 1 %", 0.01, 20.0),
    120: ("bursts, 10 %", 0.10, 2.0),
    150: ("on half the time", 0.50, 2.0),
}


def dumps(rng, channels=CHANNELS, count=DUMPS, m=M, interference=None, line=0.0):
    """(s1, s2), each dumps x channels."""
    s1, s2 = np.empty((count, channels)), np.empty((count, channels))
    level = np.ones(channels)
    if line:
        level[LINE] += line
    for d in range(count):
        x = (rng.standard_normal((m, channels)) + 1j * rng.standard_normal((m, channels))) * np.sqrt(level / 2)
        for ch, (_, share, power) in (interference or {}).items():
            on = np.ones(m, bool)
            if share < 1:                                # bursts a whole number of frames long
                period = 64
                on = (np.arange(m) + rng.integers(period)) % period < max(1, round(share * period))
                on &= rng.random(m) < share * period / max(1, round(share * period))
            x[:, ch] += np.sqrt(power) * np.exp(2j * np.pi * (0.137 * np.arange(m) + rng.random())) * on
        p = np.abs(x) ** 2
        s1[d], s2[d] = p.sum(axis=0), (p ** 2).sum(axis=0)
    return s1, s2


def expected_sk(share, power):
    """Spectral kurtosis, for many frames, of noise of power 1 plus a carrier that is on for `share`."""
    mean, square = 1 + share * power, 2 + share * (4 * power + power ** 2)
    return square / mean ** 2 - 1


def alarms(r, rng):
    print("clean noise, share of dumps flagged (simulated, 1 000 000 dumps for each M)")
    print("     M      limits at equal distance, 3 sigma           limits from the distribution")
    print("            limits          below     above            limits          below     above")
    for m in (64, 256, 1024):
        sk = clean_sk(r, rng, m, 1_000_000)
        s3, (lo, hi) = 3 * r.sk_sigma(m), r.sk_limits(m)
        print(f"  {m:4d}   {1 - s3:.3f}  {1 + s3:.3f}   {np.mean(sk < 1 - s3):8.3%}  {np.mean(sk > 1 + s3):8.3%}"
              f"        {lo:.3f}  {hi:.3f}   {np.mean(sk < lo):8.3%}  {np.mean(sk > hi):8.3%}")
    print("                                     asked for:                   0.135%    0.135%")


def clean_sk(r, rng, m, count):
    out = []
    for _ in range(0, count, 10_000):
        p = rng.standard_exponential((10_000, m), dtype=np.float32)
        out.append(r.spectral_kurtosis(p.sum(axis=1, dtype=float), (p.astype(float) ** 2).sum(axis=1), m))
    return np.concatenate(out)


def bias(r, rng):
    s1, s2 = dumps(rng, channels=1024, count=100)
    p, m = s1 / M, M
    lo, hi = r.sk_limits(m)
    cut = np.quantile(p, 0.6)
    sk = r.spectral_kurtosis(s1, s2, m)
    edge = np.quantile(np.abs(sk - 1), 0.6)
    print("clean noise of power 1, 100 dumps of 1024 frames, 1024 channels (simulated)")
    print("  flagged by                       kept    average   scatter   scatter if unbiased")
    for name, good in (("nothing", np.ones_like(p, bool)),
                       ("kurtosis, limits for 0.135 %", (sk > lo) & (sk < hi)),
                       ("kurtosis, the worst 40 %", np.abs(sk - 1) < edge),
                       ("power, 3 sigma above the mean", p < 1 + 3 / np.sqrt(m)),
                       ("power, the highest 40 %", p < cut)):
        mean, kept = r.average(p, good)
        print(f"  {name:30s} {kept.mean():6.1%}   {mean.mean():.5f}   {np.std(mean):.5f}   "
              f"{1 / np.sqrt(m * len(p) * kept.mean()):.5f}")


def survey(r, rng):
    s1, s2 = dumps(rng, interference=INTERFERENCE, line=0.02)
    sk = r.spectral_kurtosis(s1, s2, M)
    lo, hi = r.sk_limits(M)
    good = (sk > lo) & (sk < hi)
    before, after = s1.mean(axis=0) / M, r.average(s1 / M, good)
    print(f"{DUMPS} dumps of {M} frames, kurtosis limits {lo:.3f} to {hi:.3f} (simulated)")
    print("  channel                          power   kurtosis   expected   dumps kept   power after")
    for ch, (name, share, power) in INTERFERENCE.items():
        print(f"  {ch:4d}  {name:22s}   {before[ch]:6.3f}   {sk[:, ch].mean():8.3f}   {expected_sk(share, power):8.3f}   "
              f"{after[1][ch]:9.1%}   {after[0][ch]:10.3f}")
    print(f"   200 to 210  the line, +0.02   {before[LINE].mean():6.3f}   {sk[:, LINE].mean():8.3f}   {1:8.3f}   "
          f"{after[1][LINE].mean():9.1%}   {after[0][LINE].mean():10.3f}")
    clean = np.ones(CHANNELS, bool)
    clean[list(INTERFERENCE)] = False
    print(f"  all clean channels             {before[clean].mean():6.3f}   {sk[:, clean].mean():8.3f}   {1:8.3f}   "
          f"{after[1][clean].mean():9.1%}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--alarms", action="store_true")
    ap.add_argument("--bias", action="store_true")
    a = ap.parse_args()
    r = e2lab.load(__file__.replace("survey.py", "tests/x"), "rfi")
    rng = np.random.default_rng(8)
    (alarms if a.alarms else bias if a.bias else survey)(r, rng)


if __name__ == "__main__":
    main()
