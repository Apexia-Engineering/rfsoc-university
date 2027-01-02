#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Rebuild every figure in F3: python3 figures/make_figures.py

Each function returns the JSON one <Plot> draws. All randomness is seeded, so the files do not
change from run to run. The stimulus and the coverage are the labs' own. The designs are replaced by
short Python models of them, which is enough here because no figure is about a right answer.
Needs NumPy. It also prints the numbers that the lessons quote.
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LABS = HERE.parent / "labs"
sys.path[:0] = [str(LABS), str(LABS / "coverage" / "solution")]
import stimulus  # noqa: E402


def r(x, nd=3):
    return [round(float(v), nd) for v in x]


# ------------------------------------------------------------------ module 1
def total_reach():
    """How large do the totals of packet_sum get when the samples are random?"""
    rng = np.random.default_rng(1)
    totals = np.abs(rng.integers(-32768, 32768, (20_000, 256)).sum(axis=1)) / 2**20
    edges = np.linspace(0, 8, 161)
    counts, _ = np.histogram(totals, edges)
    print(f"total_reach: sigma {32768 / math.sqrt(3) * 16:,.0f}, largest of 20,000: {totals.max() * 2**20:,.0f}, "
          f"22 bits end at {2**21:,}, 24 bits at {2**23:,}")
    return {"settings": "20,000 packets · 256 uniform 16-bit samples each",
            "x": {"label": "Size of the total (millions, 2^20)", "min": 0, "max": 8.4},
            "y": {"label": "Packets per step of 0.05", "min": 0},
            "series": [{"name": "random packets", "x": r(edges[:-1]), "y": [int(c) for c in counts], "style": "step"}],
            "bands": [{"x0": 2, "x1": 8, "label": "only these totals need bits 22 and 23"}]}


# ------------------------------------------------------------------ module 2
def rounding_spectrum():
    """The same tone through a gain of 0.7071, rounded and truncated."""
    n, blocks = 2048, 200
    rng = np.random.default_rng(2)
    t = np.arange(n * blocks)
    x = np.round(3000 * np.sin(2 * np.pi * 205 / n * t) + rng.normal(0, 2, t.size)).astype(np.int64)
    w = np.hanning(n)
    series = []
    for name, nudge in (("rounded", 8192), ("rounded down", 0)):
        y = ((x * 11585 + nudge) >> 14) / 32768
        p = (np.abs(np.fft.rfft(y.reshape(blocks, n) * w, axis=1)) / (w.sum() / 2)) ** 2
        p = p.mean(axis=0)
        p[0] /= 4                                             # DC has no mirror image to add to it
        db = 10 * np.log10(p)
        print(f"rounding_spectrum: {name}: DC {db[0]:.1f} dBFS, mean {y.mean() * 32768:+.3f} steps, floor {10 * math.log10(np.median(p)):.1f}")
        series.append({"name": name, "x0": 0, "dx": round(1 / n, 8), "y": r(db, 1)})
    print(f"rounding_spectrum: half a step is {20 * math.log10(0.5 / 32768):.2f} dB below full scale")
    return {"settings": "N 2048 · 200 spectra averaged · Hann window · gain 0.7071",
            "x": {"label": "Frequency (fraction of the sample rate)", "min": 0, "max": 0.5},
            "y": {"label": "Level (dBFS per bin)", "min": -140, "max": 0}, "series": series[::-1]}


# ------------------------------------------------------------------ module 4
def hit_odds():
    """The chance that a random test has met a case at least once."""
    n = np.logspace(0, 11, 221)
    series = []
    for name, p in (("1 in 1,296", 1 / 1296), ("1 in 65,536", 1 / 65536), ("1 in 2^32", 2.0**-32)):
        series.append({"name": name, "x": [float(f"{v:.4g}") for v in n], "y": r(-100 * np.expm1(n * np.log1p(-p)), 2)})
    for n_, p in ((1000, 2**-16), (10_000, 2**-16), (100_000, 2**-16), (196_328, 2**-16)):
        print(f"hit_odds: {n_} vectors, p = {p:.3g}: {100 * (1 - (1 - p) ** n_):.2f} %")
    print(f"hit_odds: 95 % needs {math.log(0.05) / math.log(1 - 2**-16):,.0f} vectors at 1 in 65,536")
    return {"settings": "1 - (1 - p)^N", "x": {"label": "Random vectors, N", "log": True},
            "y": {"label": "Chance of at least one hit (%)", "min": 0, "max": 100}, "series": series}


def closure():
    """Coverage of cmult's inputs and outputs against the number of vectors, for two stimuli."""
    def part(v):
        return max(-32768, min(32767, (v + 16384) >> 15))

    series = []
    for name, pick in (("weighted, as in the lab", stimulus.pick), ("uniform", lambda g: g.randint(-32768, 32767))):
        rng, cov = random.Random(2), stimulus.make_coverage()
        xs, ys, closed = [], [], None
        for k in range(1, 10_001):
            a, b, c, d = (pick(rng) for _ in range(4))
            cov.sample(ar=a, ai=b, br=c, bi=d, pr=part(a * c - b * d), pi=part(a * d + b * c))
            if closed is None and k % 50 == 0 and cov.percent() == 100:
                closed = k
            if k in STEPS:
                xs.append(k)
                ys.append(round(cov.percent(), 2))
        print(f"closure: {name}: {ys[-1]} % after 10,000, {sum(len(i.bins) for i in cov.items)} bins, closed at {closed}")
        series.append({"name": name, "x": xs, "y": ys})
    return {"settings": "801 bins · every pair and all four of low, negative, zero, positive, high",
            "x": {"label": "Vectors", "log": True}, "y": {"label": "Coverage (%)", "min": 0, "max": 100}, "series": series}


STEPS = sorted({int(round(10 ** (k / 30))) for k in range(0, 121)})


def steering():
    """Module 5: draws needed to hit 25 bins twice each, when every draw is equally likely."""
    rng = random.Random(1)
    counts = []
    for _ in range(4000):
        hits, left, n = [0] * 25, 50, 0
        while left:
            k = rng.randrange(25)
            left -= hits[k] < 2
            hits[k] += 1
            n += 1
        counts.append(n)
    counts.sort()
    print(f"steering: 25 bins twice each: mean {np.mean(counts):.0f}, 95th percentile {counts[3800]}, at best 50")


# ------------------------------------------------------------------ module 7
def failing_seeds(depth=16, last=1000, clocks=199, write=0.55, read=0.60):
    """Which seeds of the regression lab meet the bug: a write and a read while the FIFO is full.
    The lab's test needs one more clock to notice, so an event on its very last clock goes unseen."""
    bad = []
    for seed in range(1, last + 1):
        rng, n = random.Random(seed), 0
        for _ in range(clocks):
            wr, rd = rng.random() < write, rng.random() < read
            rng.getrandbits(8)
            if n == depth and wr and rd:
                bad.append(seed)
                break
            n += (wr and n < depth) - (rd and n > 0)
    return bad


def seeds_needed():
    """The chance that a batch of seeds contains at least one failing one."""
    bad = failing_seeds()
    print(f"seeds_needed: {len(bad)} of 1000 fail, the first {bad[:5]}, at depth 4: {len(failing_seeds(4, 200))} of 200, "
          f"8: {len(failing_seeds(8, 200))}, 64: {len(failing_seeds(64, 200))}")
    n = np.unique(np.round(np.logspace(0, 3.5, 120)).astype(int))
    series = [{"name": f"{name} of seeds fail", "x": [int(v) for v in n], "y": r(100 * (1 - (1 - p) ** n), 2)}
              for name, p in (("4.4 %", 0.044), ("1 %", 0.01), ("0.1 %", 0.001))]
    size = [1, 2, 5, 10, 20, 50, 100]
    seen = [100 * np.mean([any(s in bad for s in range(k, k + m)) for k in range(1, 1001, m)]) for m in size]
    print("seeds_needed: measured", dict(zip(size, r(seen, 1))))
    series.append({"name": "the lab's 1,000 seeds, in batches", "x": size, "y": r(seen, 1), "style": "points"})
    for p in (0.044, 0.01, 0.001):
        print(f"seeds_needed: p = {p}: {math.log(0.05) / math.log(1 - p):.0f} seeds for 95 %, ten find it {100 * (1 - (1 - p) ** 10):.0f} %")
    return {"settings": "1 - (1 - p)^N", "x": {"label": "Seeds run, N", "log": True},
            "y": {"label": "Chance of at least one failure (%)", "min": 0, "max": 100}, "series": series}


# ------------------------------------------------------------------ module 8
def fifo_level():
    """How full does a 16-beat FIFO get? One fixed traffic mix, and one that changes every 60 clocks."""
    mixes = [(0.0, 0.9), (0.9, 0.0), (0.0, 0.2), (0.5, 0.5), (0.1, 1.0)]
    series = []
    for name, changing in (("gap 0.5, stall 0.2 throughout", False), ("a new mix every 60 clocks", True)):
        rng, n, ys, offered = random.Random(3), 0, [], False
        gap, stall = 0.5, 0.2
        for clock in range(600):
            if changing and clock % 60 == 0:
                gap, stall = rng.choice(mixes)
            offered = offered or rng.random() >= gap
            into, out = offered and n < 16, n > 0 and rng.random() >= stall
            offered = offered and not into
            n += into - out
            ys.append(n)
        print(f"fifo_level: {name}: highest level {max(ys)}, full on {100 * np.mean(np.array(ys) == 16):.0f} % of clocks")
        series.append({"name": name, "x0": 0, "dx": 1, "y": ys, "style": "step"})
    # The fixed mix for a long time, to see how deep it ever goes.
    rng, n, top = random.Random(4), 0, 0
    offered = False
    for _ in range(1_000_000):
        offered = offered or rng.random() >= 0.5
        into, out = offered and n < 16, n > 0 and rng.random() >= 0.2
        offered = offered and not into
        n += into - out
        top = max(top, n)
    print(f"fifo_level: the fixed mix reaches {top} in 1,000,000 clocks")
    return {"settings": "DEPTH 16 · 600 clocks", "x": {"label": "Clock"}, "y": {"label": "Beats inside", "min": 0, "max": 17}, "series": series}


def main() -> None:
    figures = {"total-reach": total_reach, "rounding-spectrum": rounding_spectrum, "hit-odds": hit_odds,
               "coverage-closure": closure, "seeds-needed": seeds_needed, "fifo-level": fifo_level}
    for name, make in figures.items():
        (HERE / f"{name}.json").write_text(json.dumps(make(), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    steering()


if __name__ == "__main__":
    main()
