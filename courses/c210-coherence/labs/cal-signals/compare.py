#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Every calibration signal on one simulated receiver, scored against the truth.

    python3 compare.py            errors of tone, comb, noise and pilot
    python3 compare.py --swap     two measurements that separate the splitter from the channels
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parent
sys.path[:0] = [str(LAB), str(LAB.parent)]
import c210lab  # noqa: E402
import rx  # noqa: E402
import tree as tree_mod  # noqa: E402

os.environ.setdefault("C210_SRC", "work")
c = c210lab.load(LAB / "tests" / "x", "calsig")

N = 4096
COMB = np.array([1805.0, 1835, 1895, 1925, 1985, 2015, 2075, 2105, 2195])      # clear of 1843.2 and 2150.4


def truth(r):
    """Delay (ps) and phase at FC (deg) of every channel relative to channel 0."""
    h = r.response([rx.FC])[:, 0]
    return r.delay_ps - r.delay_ps[0], rx.phase(h / h[0])


def white(n, level_dbfs, seed, band=200.0):
    """Noise of a given total level, limited to +-band MHz, periodic in n samples."""
    rng = np.random.default_rng(seed)
    f = np.fft.fftfreq(n, 1 / rx.FS)
    spec = (rng.normal(size=n) + 1j * rng.normal(size=n)) * (np.abs(f) <= band)
    x = np.fft.ifft(spec)
    return x * 10 ** (level_dbfs / 20) / np.sqrt(np.mean(np.abs(x) ** 2))


def errors(name, r, trials=20):
    """rms error over channels and captures: (delay ps or None, phase deg)."""
    d_true, p_true = truth(r)
    d_err, p_err = [], []
    for t in range(trials):
        if name == "one tone":
            x, f = rx.comb([2000.0], N, level_dbfs=-12)
            a = rx.tones(r.capture(x), f)[:, 0]
            est = [(None, rx.phase(a[i] / a[0])) for i in range(1, r.n)]
        elif name == "comb of 9":
            x, f = rx.comb(COMB, N, level_dbfs=-12 - 10 * np.log10(len(COMB)))
            a = rx.tones(r.capture(x), f)
            est = [c.comb_fit(f, a[i] / a[0], rx.FC) for i in range(1, r.n)]
        elif name == "noise":
            x = white(N, -12, t)
            y = r.capture(x)
            est = [c.noise_fit(y[0], y[i], rx.FS, 195.0) for i in range(1, r.n)]
        else:                                           # a pilot 30 dB under live traffic
            n = 32 * N if "longer" in name else N
            pilot = white(n, -42, 1000 + t)
            # traffic comes from the antennas, so it reaches each channel with a phase of its own
            turn = np.exp(2j * np.pi * np.random.default_rng(t).random(r.n))
            y = r.capture(pilot) + turn[:, None] * white(n, -12, 2000 + t)
            a = np.array([c.pilot_gain(y[i], pilot) for i in range(r.n)])
            est = [(None, rx.phase(a[i] / a[0])) for i in range(1, r.n)]
        for i, (d, p) in enumerate(est, start=1):
            if d is not None:
                d_err.append(d - d_true[i])
            p_err.append(rx.wrap(p - p_true[i]))
    rms = lambda v: float(np.sqrt(np.mean(np.square(v))))      # noqa: E731
    return (rms(d_err) if d_err else None), rms(p_err)


def table():
    print(f"{N} samples, total level -12 dBFS, 8 channels, 20 captures (simulated)")
    print(f"{'':24s}{'delay error':>14s}{'phase error at 2000 MHz':>26s}")
    for name in ("one tone", "comb of 9", "noise", "pilot at -30 dB", "pilot, 32 times longer"):
        d, p = errors(name, rx.Receiver(8, seed=4))
        print(f"{name:24s}{'cannot tell' if d is None else f'{d:.3f} ps':>14s}{p:22.3f} deg")


def swap():
    r, t = rx.Receiver(8, seed=4), tree_mod.Tree(8)
    x, f = rx.comb([2000.0], N, level_dbfs=-12)
    first = rx.tones(r.capture(x, extra=t.extra(N)), f)[:, 0]
    second = rx.tones(r.capture(x * np.exp(1j * 2.1), extra=t.extra(N, shift=1)), f)[:, 0]
    chan, tree = c.split_tree(first, second)
    _, p_true = truth(r)
    t_true = t.response([2000.0])[:, 0]
    naive = rx.wrap(rx.phase(first / first[0]) - p_true)
    solved = rx.wrap(rx.phase(chan) - p_true)
    found = rx.phase(tree)
    print("phase at 2000 MHz in degrees, relative to channel 0 (simulated)")
    print(f"{'channel':>8s}{'true':>10s}{'one capture':>13s}{'error':>8s}{'after swap':>12s}{'error':>8s}{'tree':>8s}{'true tree':>11s}")
    for i in range(8):
        print(f"{i:8d}{p_true[i]:10.2f}{rx.phase(first[i] / first[0]):13.2f}{naive[i]:8.2f}"
              f"{rx.phase(chan[i]):12.2f}{solved[i]:8.2f}{found[i]:8.2f}{rx.phase(t_true[i] / t_true[0]):11.2f}")


if __name__ == "__main__":
    swap() if "--swap" in sys.argv else table()
