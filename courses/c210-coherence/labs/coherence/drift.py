#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Two hours of phase between two channels, one reading a second (simulated).

    python3 drift.py           its Allan deviation, and the best averaging time
    python3 drift.py --snr     scatter measured from noisy captures, against 1 / sqrt(SNR N)

The record holds three things, with sizes chosen for the demonstration: 0.05 degrees rms of noise
on each reading, a room whose air conditioning swings the phase by 0.1 degrees every 20 minutes,
and a slow drift of 0.3 degrees per hour.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parent
sys.path[:0] = [str(LAB), str(LAB.parent)]
import c210lab  # noqa: E402

os.environ.setdefault("C210_SRC", "work")
c = c210lab.load(LAB / "tests" / "x", "coherence")

NOISE, SWING, SWING_S, DRIFT = 0.05, 0.1, 1200.0, 0.3
TAUS = (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000)


def record(seconds=7200, seed=3, noise=NOISE, swing=SWING, drift=DRIFT):
    t = np.arange(seconds, dtype=float)
    rng = np.random.default_rng(seed)
    return noise * rng.normal(size=seconds) + swing * np.sin(2 * np.pi * t / SWING_S) + drift * t / 3600


def allan_table():
    p = record()
    print(f"two hours, one reading a second: standard deviation {p.std():.3f} deg (simulated)")
    print(f"{'average over':>14s}{'Allan deviation':>18s}{'noise alone':>14s}")
    for m in TAUS:
        print(f"{m:12d} s{c.allan_deg(p, m):14.4f} deg{NOISE / np.sqrt(m):10.4f} deg")
    fine = np.unique(np.round(np.logspace(0, 3, 60)).astype(int))
    dev = [c.allan_deg(p, int(m)) for m in fine]
    print(f"smallest at about {fine[int(np.argmin(dev))]} s")


def captures(snr_db, n, trials, seed=0, same=False):
    """Phase differences (deg) of a tone in two channels with independent (or the same) noise."""
    rng = np.random.default_rng(seed)
    tone = np.exp(2j * np.pi * 97 * np.arange(n) / n)
    s = 10 ** (-snr_db / 20) / np.sqrt(2)
    noise = lambda: s * (rng.normal(size=(trials, n)) + 1j * rng.normal(size=(trials, n)))   # noqa: E731
    a = tone + noise()
    b = a if same else tone + noise()
    za, zb = (v @ np.conj(tone) for v in (a, b))
    return np.degrees(np.angle(zb * np.conj(za)))


def snr_table():
    print("phase difference of two channels, 400 captures each (simulated)")
    print(f"{'SNR':>8s}{'samples':>9s}{'measured':>14s}{'formula':>14s}")
    for snr, n in ((0, 256), (10, 256), (20, 256), (20, 4096), (40, 1024)):
        got = captures(snr, n, 400).std()
        print(f"{snr:5d} dB{n:9d}{got:10.4f} deg{c.pair_sigma_deg(snr, n):10.4f} deg")


if __name__ == "__main__":
    snr_table() if "--snr" in sys.argv else allan_table()
