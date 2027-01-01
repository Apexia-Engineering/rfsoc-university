#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""220 module 4: measure the offset between two clocks over a link, as PTP and White Rabbit do.

    python3 two_way.py                      four timestamps, and what each improvement buys
    python3 two_way.py --km 10              the same over 10 km of fibre
    python3 two_way.py --ddmtd 1234         read a 1234 ps phase with nothing but flip-flops

Times are in seconds. `offset` is the far clock minus the near clock.
"""
from __future__ import annotations

import argparse
import sys

import numpy as np

C = 299792458.0
# Group index of standard single-mode fibre, from Corning's SMF-28e+ data sheet.
N_1310, N_1550 = 1.4676, 1.4682
TICK = 8e-9                       # the 125 MHz clock of gigabit Ethernet


def fibre(metres: float, index: float) -> float:
    return metres * index / C


def stamp(t: float, tick: float) -> float:
    """A hardware timestamp: the clock edge that saw the message."""
    return np.ceil(t / tick - 1e-9) * tick if tick else t


def exchange(offset: float, there: float, back: float, t0: float, tick: float, gap: float = 1e-3):
    """One sync and one delay request. Returns t1, t2, t3, t4, each read on the local clock."""
    t1 = stamp(t0, tick)
    t2 = stamp(t1 + there + offset, tick)
    t3 = stamp(t2 + gap, tick)
    t4 = stamp(t3 - offset + back, tick)
    return t1, t2, t3, t4


def solve(t1, t2, t3, t4) -> tuple[float, float]:
    """(offset, one-way delay), assuming the link takes as long in each direction."""
    return ((t2 - t1) - (t4 - t3)) / 2, ((t2 - t1) + (t4 - t3)) / 2


def solve_wr(t1, t2, t3, t4, alpha: float, fixed_there: float = 0.0, fixed_back: float = 0.0) -> tuple[float, float]:
    """The same with White Rabbit's link model: remove the calibrated electronics delays, then split the
    fibre's share of the round trip in the known ratio 1 + alpha between the two directions."""
    round_trip = (t2 - t1) + (t4 - t3) - fixed_there - fixed_back
    there = round_trip * (1 + alpha) / (2 + alpha) + fixed_there
    return t2 - t1 - there, there


def ddmtd(phase: float, n: int = 14, f: float = 125e6, jitter: float = 0.0, seed: int = 0) -> float:
    """Digital dual mixer time difference: sample two 125 MHz clocks with a third that is slower by one
    part in 2^n + 1. Each output is a slow copy of its clock, so a phase of picoseconds becomes a delay of
    whole samples that a counter can measure. Returns the phase read, in seconds."""
    size = 2 ** n
    k = np.arange(3 * size)
    rng = np.random.default_rng(seed)
    noise = rng.normal(0, jitter * f, (2, k.size)) if jitter else np.zeros((2, k.size))
    helper = k * (size + 1) / size                       # helper clock edges, in periods of the 125 MHz clock
    a = ((helper + noise[0]) % 1) < 0.5
    b = ((helper - phase * f + noise[1]) % 1) < 0.5

    def edge(s, start):
        """Jitter turns one slow edge into a burst of changes. Average over 257 samples to find its middle."""
        m = np.convolve(s, np.ones(257) / 257, "same")
        k = np.flatnonzero((m[:-1] < 0.5) & (m[1:] >= 0.5))
        k = k[k >= start][0]
        return k + 1 - (m[k + 1] - 0.5) / (m[k + 1] - m[k])

    ea = edge(a, size // 2)
    eb = edge(b, int(ea) - 1 - (0 if phase >= 0 else size // 2))
    return float((eb - ea) / size / f)


def compare(km: float, offset: float, n: int, seed: int) -> list[tuple[str, float, float]]:
    """(method, mean error, scatter) of the offset over n exchanges, in seconds."""
    rng = np.random.default_rng(seed)
    there, back = fibre(km * 1e3, N_1550), fibre(km * 1e3, N_1310)
    fixed_there, fixed_back = 212e-9, 205e-9             # electronics delays, an example
    rows = {k: [] for k in ("software timestamps", "hardware timestamps, 8 ns", "plus phase (2 ps)", "plus link model")}
    for _ in range(n):
        t0 = rng.uniform(0, 1)
        # Software stamps are late by however long the operating system took to notice.
        t = exchange(offset, there + fixed_there, back + fixed_back, t0, 0)
        wait = rng.gamma(2.0, 5e-6, 4)
        rows["software timestamps"].append(solve(t[0] - wait[0], t[1] + wait[1], t[2] - wait[2], t[3] + wait[3])[0])
        # The far clock slides against the near one, so the rounding is different every time.
        slide = rng.uniform(-TICK, TICK)
        rows["hardware timestamps, 8 ns"].append(
            solve(*exchange(offset + slide, there + fixed_there, back + fixed_back, t0, TICK))[0] - slide)
        fine = np.array(t) + rng.normal(0, 2e-12, 4)
        rows["plus phase (2 ps)"].append(solve(*fine)[0])
        rows["plus link model"].append(solve_wr(*fine, N_1550 / N_1310 - 1, fixed_there, fixed_back)[0])
    return [(k, float(np.mean(v)) - offset, float(np.std(v))) for k, v in rows.items()]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--km", type=float, default=1.0, help="fibre length")
    ap.add_argument("--offset", type=float, default=1234.567, help="true offset in ns")
    ap.add_argument("--ddmtd", type=float, metavar="PS", help="measure this phase with a simulated DDMTD")
    a = ap.parse_args()
    if a.ddmtd is not None:
        for j in (0.0, 5e-12):
            got = ddmtd(a.ddmtd * 1e-12, jitter=j)
            print(f"true {a.ddmtd:.1f} ps, read {got * 1e12:.1f} ps with {j * 1e12:.0f} ps of clock jitter; one count is {TICK / 2 ** 14 * 1e12:.3f} ps")
        return 0
    print(f"{a.km:g} km of fibre, 1550 nm one way and 1310 nm the other, 400 exchanges")
    print(f"{'method':28s} {'mean error':>12s} {'scatter':>12s}")
    for name, mean, sd in compare(a.km, a.offset * 1e-9, 400, 220):
        print(f"{name:28s} {mean * 1e12 + 0.0:9.0f} ps {sd * 1e12:9.1f} ps")
    return 0


if __name__ == "__main__":
    sys.exit(main())
