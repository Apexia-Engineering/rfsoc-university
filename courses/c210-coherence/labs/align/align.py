#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""8 or 16 simulated channels from power-on to steady state, aligned by your code.

    python3 align.py [--channels 16] [--minutes 60] [--limit 1.0] [--once] [--ignore-tree]

The receiver is labs/rx.py: every channel has its own gain, tilt, delay and phase, and a phase that
moves about 0.5 degrees per deg C. One channel also has a cable 1.2 m longer than the rest. The
board warms up by 25 deg C with a time constant of 10 minutes, a little more at one end than at the
other. A comb of nine tones reaches every channel through a splitter with errors of its own.

What is printed is the truth, which only a simulation can know: the channels' own responses after
correction, without the splitter in the way.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parent
sys.path[:0] = [str(LAB), str(LAB.parent), str(LAB.parent / "cal-signals"), str(LAB.parent / "frac-delay")]
import c210lab  # noqa: E402
import fd  # noqa: E402
import rx  # noqa: E402
import tree as tree_mod  # noqa: E402

os.environ.setdefault("C210_SRC", "work")
aligner = c210lab.load(LAB / "tests" / "x", "aligner")

N = 4096
COMB = np.array([1805.0, 1835, 1895, 1925, 1985, 2015, 2075, 2105, 2195])      # clear of 1843.2 and 2150.4
LONG_CHANNEL, LONG_PS = 5, 1200 * 4.3                                          # 1.2 m of cable


class Bench:
    """Receiver, splitter, comb and the correction that is loaded right now."""

    def __init__(self, channels=8, seed=2, tree_known=True):
        self.r = rx.Receiver(channels, seed=seed)
        self.r.delay_ps[LONG_CHANNEL] += LONG_PS
        self.tree = tree_mod.Tree(channels, seed=seed + 50)
        self.tree_known = tree_known
        self.x, self.f = rx.comb(COMB, N, level_dbfs=-24)
        self.lean = np.linspace(-0.1, 0.1, channels)          # one end of the board runs warmer
        unit = np.zeros(aligner.NT, dtype=complex)
        unit[aligner.NT // 2] = 1
        self.shifts, self.taps = np.zeros(channels, dtype=int), [fd.quantize(unit)] * channels

    def rise(self, t_s):
        return rx.warm_up(t_s) * (1 + self.lean)

    def measure(self, t_s):
        """What the receiver sees when the comb is switched in: amplitude of each tone, per channel."""
        y = self.r.capture(self.x, rise=self.rise(t_s), extra=self.tree.extra(N))
        return rx.tones(y, self.f)

    def calibrate(self, t_s):
        known = self.tree.response(self.f) if self.tree_known else None
        self.shifts, self.taps = aligner.solve(self.f, self.measure(t_s), rx.FC, rx.FS, known)

    def corrected(self, t_s, f=None):
        """True response of every channel after its correction: (channels, frequencies)."""
        f = self.f if f is None else np.asarray(f)
        nu = (f - rx.FC) / rx.FS
        h = self.r.response(f, self.rise(t_s))
        out = []
        for i in range(self.r.n):
            taps = (self.taps[i][0] + 1j * self.taps[i][1]) / 2**fd.COEF_F
            out.append(h[i] * fd.response(taps, nu) * np.exp(-2j * np.pi * nu * self.shifts[i]))
        return np.array(out)

    def spread(self, t_s):
        """Worst phase of any channel from the group's mean direction, over the band, and loss in dB."""
        w = self.corrected(t_s, np.linspace(*rx.BAND, 41))
        mean = w.mean(axis=0)
        return float(np.abs(rx.phase(w / mean)).max()), float(rx.combining_loss_db(w).max())

    def moved(self, t_s):
        """What the calibrator itself can see: the largest phase change since the taps were loaded."""
        w = self.measure(t_s) / (self.tree.response(self.f) if self.tree_known else 1)
        nu = (self.f - rx.FC) / rx.FS
        for i in range(self.r.n):
            taps = (self.taps[i][0] + 1j * self.taps[i][1]) / 2**fd.COEF_F
            w[i] *= fd.response(taps, nu) * np.exp(-2j * np.pi * nu * self.shifts[i])
        return float(np.abs(rx.phase(w / w[0])).max())


def run(channels=8, minutes=60.0, limit=1.0, once=False, tree_known=True, step_s=30.0, seed=2):
    """Returns (rows, calibrations): rows are (time s, rise, worst phase deg, loss dB, calibrated?)."""
    b = Bench(channels, seed, tree_known)
    b.calibrate(0.0)
    last, interval, due, rows, count = 0.0, 60.0, 60.0, [], 1
    for t in np.arange(0.0, minutes * 60 + 1, step_s):
        did = t == 0
        before = b.spread(t)
        if not once and t >= due:
            interval = aligner.next_interval(t - last, b.moved(t), limit)
            b.calibrate(t)
            last, due, did, count = t, t + interval, True, count + 1
        rows.append((t, float(rx.warm_up(t)), *before, did))
    return rows, count


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--channels", type=int, default=8)
    ap.add_argument("--minutes", type=float, default=60.0)
    ap.add_argument("--limit", type=float, default=1.0, help="largest phase error to allow, in degrees")
    ap.add_argument("--once", action="store_true", help="calibrate at power-on only")
    ap.add_argument("--ignore-tree", action="store_true", help="treat the splitter as perfect")
    a = ap.parse_args()
    b = Bench(a.channels, tree_known=not a.ignore_tree)
    p0, l0 = b.spread(0)
    print(f"{a.channels} channels, {rx.BAND[0]:g} to {rx.BAND[1]:g} MHz (simulated)")
    print(f"before calibration: worst phase {p0:.1f} deg, combining loss {l0:.1f} dB")
    rows, count = run(a.channels, a.minutes, a.limit, a.once, not a.ignore_tree)
    print(f"{'minute':>8s}{'rise':>9s}{'worst phase':>14s}{'loss':>12s}")
    shown = {0, 1, 2, 5, 10, 20, 30, 45, 60, 90, 120}
    for t, rise, worst, loss, _ in rows[1:]:
        if t / 60 in shown:
            print(f"{t / 60:8.0f}{rise:7.1f} C{worst:10.2f} deg{loss:9.4f} dB")
    worst = max(r[2] for r in rows[1:])
    print(f"{count} calibration{'s' if count > 1 else ''}; worst phase at any time {worst:.2f} deg")


if __name__ == "__main__":
    main()
