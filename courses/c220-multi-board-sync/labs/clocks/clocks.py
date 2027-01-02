#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""220 modules 1 and 3: what a clock error does, how steady a clock is, and what GPS can fix.

    python3 clocks.py --ppb 1 --rf 1000        a frequency error in units you can feel
    python3 clocks.py --gpsdo                  an oven oscillator, a GPS receiver, and the two together
    python3 clocks.py --judge phase.csv        name the shape of a phase record (time in s, phase in degrees)

Time error is called x and is in seconds. Fractional frequency is y, which has no unit: 1e-9 is
one part per billion. y is the slope of x.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass

import numpy as np

DAY = 86400.0


# ---------------------------------------------------------------- what an error costs
def cost(y: float, rf_hz: float, fs_hz: float) -> dict[str, float]:
    """A steady fractional frequency error y, in everyday units."""
    return {
        "ns gained per second": y * 1e9,
        "us gained per day": y * DAY * 1e6,
        "Hz of error at the RF": y * rf_hz,
        "degrees of phase per second at the RF": 360 * y * rf_hz,
        "samples gained per second": y * fs_hz,
        "seconds until one sample is gained": 1 / (abs(y) * fs_hz) if y else float("inf"),
    }


# ---------------------------------------------------------------- how steady is it
def adev(x: np.ndarray, tau0: float, m: int) -> float:
    """Overlapping Allan deviation at tau = m * tau0, from time errors x spaced tau0 apart."""
    x = np.asarray(x, float)
    d = x[2 * m:] - 2 * x[m:-m] + x[:-2 * m]          # how badly the last interval predicted the next one
    if d.size < 1:
        raise ValueError("the record is too short for this tau")
    return float(np.sqrt(np.mean(d * d) / 2) / (m * tau0))


def octaves(n: int) -> list[int]:
    """Averaging factors 1, 2, 4 and so on, stopping where a quarter of the record is used."""
    return [2 ** k for k in range(int(np.log2(n / 4)) + 1)]


# ---------------------------------------------------------------- clock models
@dataclass
class Osc:
    """Three numbers describe most oscillators well enough to think with."""

    white_fm: float            # Allan deviation at 1 s
    random_walk: float         # grows as the square root of time: Allan deviation at 1 s of the walk
    offset: float = 0.0        # steady error
    aging_per_day: float = 0.0


# White FM set from data sheets (see the lesson's sources). The random walks are our choice, so that the
# curves turn up within an hour or so, as the published curves of such parts do.
TCXO = Osc(white_fm=1e-9, random_walk=3e-11, offset=1e-6)
OCXO = Osc(white_fm=5e-12, random_walk=2e-13, offset=2e-9, aging_per_day=3e-10)


def oscillator(o: Osc, n: int, tau0: float, rng: np.random.Generator) -> np.ndarray:
    """Time error of a free-running oscillator, n + 1 points tau0 apart."""
    y = o.offset + o.aging_per_day * np.arange(n) * tau0 / DAY
    y = y + o.white_fm / np.sqrt(tau0) * rng.standard_normal(n)
    y = y + o.random_walk * np.sqrt(3 * tau0) * np.cumsum(rng.standard_normal(n))
    return np.concatenate([[0.0], np.cumsum(y) * tau0])


def gps_pps(n: int, tau0: float, rng: np.random.Generator, white: float = 10e-9, slow: float = 8e-9,
            slow_tau: float = 1800.0) -> np.ndarray:
    """Time error of a GPS receiver's PPS: jitter from pulse to pulse, and a slower wander as the
    satellites and the ionosphere change. It never runs away, because GPS time does not."""
    a = np.exp(-tau0 / slow_tau)
    w = np.empty(n + 1)
    w[0] = slow * rng.standard_normal()
    for i, e in enumerate(rng.standard_normal(n) * slow * np.sqrt(1 - a * a)):
        w[i + 1] = a * w[i] + e
    return w + white * rng.standard_normal(n + 1)


def discipline(osc_x: np.ndarray, gps_x: np.ndarray, tau0: float, tc: float) -> np.ndarray:
    """A GPSDO: average the PPS a little, then steer the oscillator with a slow proportional and
    integral loop of time constant tc. Below tc the output is the oscillator. Above it, GPS."""
    wn = 1 / tc
    kp, ki = 2 * 0.9 * wn, wn * wn
    dy = np.diff(osc_x)                                # what the oscillator does on its own in each step
    out = np.empty_like(osc_x)
    out[0] = gps_x[0]
    integ = -dy[0] / tau0                              # start with the steady error already learned
    err = 0.0
    for i in range(dy.size):
        err += (gps_x[i] - out[i] - err) * min(1.0, 8 * tau0 / tc)
        integ += ki * err * tau0
        out[i + 1] = out[i] + dy[i] + (kp * err + integ) * tau0
    return out


# ---------------------------------------------------------------- read a phase record
def judge(t: np.ndarray, phase_deg: np.ndarray, rf_hz: float, f_ref_hz: float = 10e6) -> tuple[str, str]:
    """Name the shape of the phase between two boards: locked, drift, jump, wander or random."""
    t, p = np.asarray(t, float), np.asarray(phase_deg, float)
    p = np.degrees(np.unwrap(np.radians(p)))
    step = np.diff(p)
    # Steps spread evenly over +-180 degrees have a standard deviation of 104: the phase is not being tracked.
    if np.std(step) > 80:
        return "random", "no fixed relation from one capture to the next: the boards do not share a clock"
    noise = 1.4826 * np.median(np.abs(step - np.median(step))) / np.sqrt(2) + 1e-9
    k = int(np.argmax(np.abs(step - np.median(step))))
    jump = float(step[k] - np.median(step))
    left, right = p[: k + 1], p[k + 1:]
    if abs(jump) > 12 * noise and min(left.size, right.size) >= 5:
        after = float(np.median(right[:20]) - np.median(left[-20:]))
        return "jump", f"{after:+.1f} deg at {t[k + 1]:.0f} s, {after / 360 / rf_hz * 1e12:+.0f} ps and steady either side"
    slope, icpt = np.polyfit(t, p, 1)
    resid = p - (slope * t + icpt)
    span = abs(slope) * (t[-1] - t[0])
    if span > 10 * max(resid.std(), noise) and span > 5:
        return "drift", f"{slope:+.3g} deg/s, so the clocks differ by {slope / 360 / rf_hz * 1e9:+.3g} ppb: not locked"
    smooth = np.convolve(p, np.ones(9) / 9, "valid")
    if np.ptp(smooth) > 6 * noise and np.ptp(smooth) > 2:
        return "wander", f"{np.ptp(smooth):.1f} deg peak to peak with no net slope: locked, and something is changing temperature"
    return "locked", f"constant at {np.median(p):.1f} deg, {p.std():.2f} deg RMS"


# ---------------------------------------------------------------- command line
def show_gpsdo(hours: float, seed: int) -> None:
    rng = np.random.default_rng(seed)
    n = int(hours * 3600)
    free = oscillator(OCXO, n, 1.0, rng)
    gps = gps_pps(n, 1.0, rng)
    lock = discipline(free, gps, 1.0, 1000.0)
    print(f"{hours:g} hours, simulated. Time error, peak to peak:")
    print(f"  free OCXO {np.ptp(free) * 1e9:10.0f} ns\n  GPS PPS   {np.ptp(gps) * 1e9:10.0f} ns\n  GPSDO     {np.ptp(lock) * 1e9:10.0f} ns")
    print(f"{'tau (s)':>8s} {'free OCXO':>11s} {'GPS PPS':>11s} {'GPSDO':>11s}   Allan deviation")
    for m in octaves(n):
        print(f"{m:8d} {adev(free, 1, m):11.1e} {adev(gps, 1, m):11.1e} {adev(lock, 1, m):11.1e}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ppb", type=float, help="frequency error in parts per billion")
    ap.add_argument("--rf", type=float, default=1000.0, help="RF in MHz")
    ap.add_argument("--fs", type=float, default=4915.2, help="sample rate in MSPS")
    ap.add_argument("--gpsdo", action="store_true")
    ap.add_argument("--hours", type=float, default=12.0)
    ap.add_argument("--seed", type=int, default=220)
    ap.add_argument("--judge", metavar="CSV", help="two columns: time in s, phase in degrees")
    a = ap.parse_args()
    if a.ppb is not None:
        print(f"{a.ppb:g} ppb, {a.rf:g} MHz, {a.fs:g} MSPS")
        for k, v in cost(a.ppb * 1e-9, a.rf * 1e6, a.fs * 1e6).items():
            print(f"  {v:12.4g}  {k}")
    elif a.gpsdo:
        show_gpsdo(a.hours, a.seed)
    elif a.judge:
        t, p = np.loadtxt(a.judge, delimiter=",", unpack=True, comments="#", usecols=(0, 1))
        print("{}: {}".format(*judge(t, p, a.rf * 1e6)))
    else:
        ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
