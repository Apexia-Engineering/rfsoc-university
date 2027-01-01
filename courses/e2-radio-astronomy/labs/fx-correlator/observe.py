#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Two antennas, 150 m apart: calibrate on a bright source, then track a weak one for two minutes.

    python3 observe.py             with fringe stopping
    python3 observe.py --no-stop   without it
"""
import argparse
import os
import sys
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parent
sys.path[:0] = [str(LAB), str(LAB.parent)]
import e2lab  # noqa: E402
import two_dishes  # noqa: E402

os.environ.setdefault("E2_SRC", "work")

BRIGHT = dict(dec=40.0, ha=-25.0, power=0.5)         # power against the noise of one receiver
WEAK = dict(dec=40.0, ha=20.0, power=0.02)
STEP, STEPS, FRAMES = 1.0, 120, 500                  # a short capture every second


def correlate(c, x1, x2, n):
    a, b = c.f_engine(x1, n), c.f_engine(x2, n)
    return c.visibility(a, b), c.visibility(a, a).real, c.visibility(b, b).real


def calibrate(c, dishes, rng, frames=8000):
    """(delay, phase, correction per channel) of the receivers, from a source whose place is known."""
    x1, x2 = dishes.capture(BRIGHT["dec"], BRIGHT["ha"], BRIGHT["power"], frames, rng)
    v, p1, p2 = correlate(c, x1, x2, dishes.n)
    rho = c.coefficient(v, p1, p2)
    tau_sky = c.geometric_delay(dishes.east[1], BRIGHT["dec"], BRIGHT["ha"])
    raw = c.fit_delay(rho, dishes.f)
    left = c.fit_delay(c.stop(rho, dishes.f, tau_sky), dishes.f)
    fix = np.exp(-1j * (left[1] + 2 * np.pi * (dishes.f - dishes.f.mean()) * left[0]))
    return dict(tau_sky=tau_sky, raw=raw, left=left, fix=fix, rho=rho)


def track(c, dishes, fix, rng, stop=True, source=WEAK):
    """One correlation coefficient per channel and second."""
    out = []
    for k in range(STEPS):
        ha = two_dishes.hour_angle(source["ha"], k * STEP)
        x1, x2 = dishes.capture(source["dec"], ha, source["power"], FRAMES, rng)
        rho = c.coefficient(*correlate(c, x1, x2, dishes.n)) * fix
        if stop:
            rho = c.stop(rho, dishes.f, c.geometric_delay(dishes.east[1], source["dec"], ha))
        out.append(rho)
    return np.array(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-stop", action="store_true")
    a = ap.parse_args()
    c = e2lab.load(__file__.replace("observe.py", "tests/x"), "correlate")
    rng = np.random.default_rng(4)
    d = two_dishes.Array()
    cal = calibrate(c, d, rng)
    print(f"bright source: geometry says {1e9 * cal['tau_sky']:+.2f} ns, the phase slope says {1e9 * cal['raw'][0]:+.2f} ns")
    print(f"left for the receivers: {1e9 * cal['left'][0]:+.2f} ns and {np.degrees(cal['left'][1]):+.1f} degrees at mid band")
    rho = track(c, d, cal["fix"], rng, stop=not a.no_stop)
    expect = WEAK["power"] / (1 + WEAK["power"])
    print("weak source, averaged over the middle of the band (simulated)")
    print("  time averaged     amplitude      phase   expected noise")
    for t in (1, 10, 27, 60, 120):
        v = rho[:t, d.band].mean()
        noise = 1 / np.sqrt(t * FRAMES * rho[0, d.band].size)
        print(f"  {t:8.0f} s         {abs(v):.4f}   {np.degrees(np.angle(v)):+7.1f}        {noise:.4f}")
    print(f"put in: amplitude {expect:.4f}, phase 0 after calibration")


if __name__ == "__main__":
    main()
