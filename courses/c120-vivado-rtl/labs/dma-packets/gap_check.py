#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Find beats that are missing from a capture of a steady tone.

    python3 gap_check.py --simulate              a made-up capture with one beat missing
    python3 gap_check.py capture.npy --beat 8    a capture you saved with numpy.save

A tone's phase moves by the same amount from sample to sample. If samples were lost, the phase
jumps. The spectrum hides this well: a few lost beats only raise the skirts of the tone.
Needs a tone well above the noise, and NumPy.
"""
from __future__ import annotations

import argparse
import math

import numpy as np


def find_gaps(x: np.ndarray, beat: int = 8, limit_deg: float = 20.0) -> list[tuple[int, float]]:
    """(sample index, phase jump in degrees) for every place where the phase does not go on smoothly.

    The phase is averaged over each beat before the comparison, which keeps noise out."""
    n = len(x) // beat * beat
    step = np.angle(np.sum(x[1:n] * np.conj(x[:n - 1])))                 # average turn per sample
    flat = (x[:n] * np.exp(-1j * step * np.arange(n))).reshape(-1, beat).mean(axis=1)
    jump = np.degrees(np.angle(flat[1:] * np.conj(flat[:-1])))
    jump -= np.median(jump)
    return [(int((k + 1) * beat), float(jump[k])) for k in np.flatnonzero(np.abs(jump) > limit_deg)]


def simulated(n: int = 32768, lost_at: int | None = 20480, lost: int = 8, fs: float = 2457.6, f: float = 171.3,
              snr_db: float = 45.0, seed: int = 1) -> np.ndarray:
    """A complex tone at f MHz with noise, and `lost` samples missing after sample lost_at."""
    rng = np.random.default_rng(seed)
    t = np.arange(n + lost)
    x = np.exp(2j * math.pi * f / fs * t)
    if lost_at is not None:
        x = np.delete(x, slice(lost_at, lost_at + lost))
    x = x[:n]
    s = 10 ** (-snr_db / 20) / math.sqrt(2)
    return 0.25 * (x + s * (rng.standard_normal(n) + 1j * rng.standard_normal(n)))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?")
    ap.add_argument("--beat", type=int, default=8, help="samples in one beat of the stream")
    ap.add_argument("--simulate", action="store_true")
    args = ap.parse_args()
    if not args.file and not args.simulate:
        ap.error("give a .npy file, or --simulate")
    x = simulated() if args.simulate else np.load(args.file)
    gaps = find_gaps(x, args.beat)
    for at, deg in gaps:
        print(f"sample {at}: the phase jumps by {deg:+.0f} degrees")
    print(f"{len(gaps)} gap(s) in {len(x)} samples" if gaps else f"no gap in {len(x)} samples")


if __name__ == "__main__":
    main()
