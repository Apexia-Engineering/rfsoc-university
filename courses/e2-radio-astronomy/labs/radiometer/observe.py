#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A simulated total power receiver whose gain drifts, and three ways to use it.

    python3 observe.py                  average longer and longer
    python3 observe.py --steady         the same receiver with a perfectly steady gain
    python3 observe.py --switched       switch between the sky and a reference every second

Every reading is the mean power in BW over DT. Its noise follows from the radiometer equation, and the
gain is a random walk. The size of the walk is a choice, made to look like a receiver without
temperature control. It is not a measurement.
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

TSYS, BW, DT = 50.0, 1e6, 0.1        # K, Hz, seconds for one reading
WALK = 2.0e-4                        # rms gain step from one second to the next, as a fraction
HOURS = 4


def record(hours=HOURS, walk=WALK, source=0.0, seed=1):
    """Readings in kelvin, one every DT: (Tsys + source) x (1 + gain drift), with radiometer noise."""
    rng = np.random.default_rng(seed)
    n = int(hours * 3600 / DT)
    gain = np.cumsum(rng.normal(0, walk * np.sqrt(DT), n))
    t = TSYS + np.broadcast_to(source, n)
    return t * (1 + gain) * (1 + rng.normal(0, 1 / np.sqrt(BW * DT), n))


def switched(source, hours=HOURS, period=1.0, walk=WALK, seed=1):
    """(on, off) means for each switching cycle: half of it on the source, half on a reference."""
    half = int(round(period / 2 / DT))
    n = int(hours * 3600 / DT)
    on_source = (np.arange(n) // half) % 2 == 0
    x = record(hours, walk, np.where(on_source, source, 0.0), seed)
    cycles = n // (2 * half)
    x = x[:cycles * 2 * half].reshape(cycles, 2, half).mean(axis=2)
    return x[:, 0], x[:, 1]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--steady", action="store_true")
    ap.add_argument("--switched", action="store_true")
    a = ap.parse_args()
    r = e2lab.load(__file__.replace("observe.py", "tests/x"), "radiometer")
    walk = 0.0 if a.steady else WALK
    times = [0.1, 1, 3, 10, 30, 100, 300, 1000]
    if a.switched:
        on, off = switched(0.0, period=1.0, walk=walk)
        x, dt, factor = TSYS * (on - off) / off, 1.0, 2.0
        times = times[1:]
        print("sky minus reference, switched every half second (simulated)")
    else:
        x, dt, factor = record(walk=walk), DT, 1.0
        print(f"total power, {TSYS:.0f} K system, {BW / 1e6:.0f} MHz, {HOURS} hours (simulated)")
    print("  average over     scatter   " + ("2 x T / sqrt(B t)  " if a.switched else "radiometer equation") + "   ratio")
    for t in times:
        got = r.allan_deviation(x, int(round(t / dt)))
        want = factor * r.rms_kelvin(TSYS, BW, t)
        print(f"  {t:8.1f} s   {1e3 * got:7.2f} mK          {1e3 * want:7.2f} mK   {got / want:6.2f}")


if __name__ == "__main__":
    main()
