#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Rebuild every figure in 201: python3 figures/make_figures.py

Each function returns the JSON one <Plot> draws. Everything is simulated with the course's own labs,
or computed, and every random number is seeded, so the files do not change from run to run. Needs NumPy.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LABS = HERE.parent / "labs"
sys.path[:0] = [str(LABS / "skew"), str(LABS / "mts-model")]
import mts_model as mm  # noqa: E402
import skew  # noqa: E402

OPEN = mm.PLANS["open"]


def r(x, nd=3):
    return [None if v is None or not np.isfinite(v) else round(float(v), nd) for v in np.asarray(x, dtype=float)]


def captures():
    """Module 1: the same 250 MHz tone in two tiles, without and with MTS."""
    off = mm.power_ups(OPEN, boots=6, mts=False, seed=1)
    assert off.skew[0, 2] == 11  # the lesson quotes it
    n = 48
    x = mm.capture(off, 0, [250.0], n=n, snr_db=45)
    return {"settings": "4000 MSPS · 250 MHz TONE · NO MTS",
            "x": {"label": "sample number", "min": 0, "max": n - 1}, "y": {"label": "fraction of full scale", "min": -1, "max": 1},
            "series": [{"name": "tile 0", "x0": 0, "dx": 1, "y": r(x[0]), "style": "line"},
                       {"name": "tile 2", "x0": 0, "dx": 1, "y": r(x[2]), "style": "line", "dash": True}]}


def start_ups():
    """Module 1: tile 1 against tile 0 over 500 power-ups without MTS."""
    res = mm.power_ups(OPEN, boots=500, mts=False, seed=1)
    v = res.skew[:, 1].astype(int)
    k = np.arange(-24, 25)
    return {"settings": "4000 MSPS · 500 POWER-UPS · NO MTS",
            "x": {"label": "skew of tile 1 against tile 0, samples", "min": -24, "max": 24}, "y": {"label": "power-ups", "min": 0},
            "series": [{"name": "power-ups", "x": k.tolist(), "y": [int((v == i).sum()) for i in k], "style": "stem"}]}


def phase_log():
    """Module 1: phase between two tiles at 1030 MHz, read once a minute, with five restarts."""
    res = mm.power_ups(OPEN, boots=6, mts=False, seed=3)
    rng = np.random.default_rng(5)
    t, p = [], []
    for b in range(6):
        for m in range(10):
            t.append(b * 10 + m)
            p.append(float(skew.wrap(-skew.degrees(res.skew[b, 1] * 250.0, 1030.0) + rng.normal(0, 0.15))))
    return {"settings": "1030 MHz TONE INTO TWO TILES · ONE READING A MINUTE",
            "x": {"label": "minutes", "min": 0, "max": 59}, "y": {"label": "phase of tile 1 against tile 0, degrees", "min": -180, "max": 180, "ticks": [-180, -90, 0, 90, 180]},
            "series": [{"name": "phase", "x": t, "y": r(p, 2), "style": "points"}]}


def capture_window():
    """Module 2: which clock catches SYSREF, against when it arrives. 500 MHz PL clock."""
    b = mm.Board()
    x = np.arange(0, 2001, 20.0)
    s = math.hypot(b.boot_wander, b.edge_jitter)
    edge = 2000 + b.aperture_ps
    late = [0.5 * (1 + math.erf((v - edge) / s / math.sqrt(2))) for v in x]
    return {"settings": "500 MHz PL CLOCK · 60 ps RMS WANDER BETWEEN POWER-UPS",
            "x": {"label": "arrival of SYSREF after a PL clock edge, ps", "min": 0, "max": 2000},
            "y": {"label": "chance of landing one clock late", "min": 0, "max": 1},
            "bands": [{"x0": 285, "x1": 1035, "label": "safe by the timing report"}],
            "series": [{"name": "this board", "x": x.tolist(), "y": r(late, 4), "style": "line"}]}


def phase_lines():
    """Module 4: four faults, four lines."""
    f = np.array(skew.DEFAULT_TONES)
    fs, t1 = 4915.2, skew.sample_ps(4915.2)
    cases = [("12 ps of cable", dict(skew_samples=0, extra_ps=12)), ("1 sample late", dict(skew_samples=1)),
             ("P and N swapped", dict(skew_samples=0, invert=True)), ("NCO phase 65 deg", dict(skew_samples=0, phase_deg=65))]
    series = []
    for name, kw in cases:
        a, b = skew.simulate(freqs_mhz=f, fs_msps=fs, snr_db=40, n=4096, **kw)
        d = skew.phase_difference(a, b, f, fs)
        if name.startswith("P"):
            d = np.abs(d)
        series.append({"name": name, "x": f.tolist(), "y": r(d, 2), "style": "line"})
    assert abs(t1 - 203.4505) < 1e-3
    return {"settings": "4915.2 MSPS · 11 TONES · 40 dB SNR EACH · N 4096",
            "x": {"label": "frequency, MHz", "min": 0, "max": 1500}, "y": {"label": "phase of B minus phase of A, degrees", "min": -120, "max": 200, "ticks": [-90, 0, 90, 180]},
            "lines": [{"y": 0}], "series": series}


def noise_limit():
    """Module 4: best possible skew error from one 1 GHz tone, and what the tool achieves."""
    snr = np.arange(0, 71, 5.0)
    series = []
    for n in (1024, 16384):
        series.append({"name": f"limit, N {n}", "x": snr.tolist(), "y": r([skew.sigma_skew_tone_ps(1000, n, s) for s in snr], 6), "style": "line", "dash": n > 2000})
    pts, got = [5.0, 20.0, 35.0, 50.0], []
    for s in pts:
        d = [skew.phase_difference(*skew.simulate(0, [1000.0], 4915.2, 1024, s, seed=i, bits=16), [1000.0], 4915.2)[0] for i in range(200)]
        got.append(float(np.std(d)) / 360 / 1000 * 1e6)
    series.append({"name": "skew.py, N 1024", "x": pts, "y": r(got, 5), "style": "points"})
    return {"settings": "1000 MHz TONE · TWO CHANNELS · WHITE NOISE",
            "x": {"label": "SNR of each channel, dB", "min": 0, "max": 70}, "y": {"label": "skew error, ps rms", "log": True, "min": 0.0001, "max": 100},
            "lines": [{"y": 0.05, "label": "0.01 mm of cable"}], "series": series}


def parabola_bias():
    """Module 4: error of the three-point parabola against the cross spectrum."""
    fr = np.arange(-0.5, 0.501, 0.05)
    p, c = [], []
    for v in fr:
        a, b = skew.simulate(v, skew.DEFAULT_TONES, 4915.2, 8192, 90, bits=16)
        p.append((skew.parabola(a, b) - v) * skew.sample_ps(4915.2))
        c.append((skew.cross_spectrum(a, b, 4915.2) - v) * skew.sample_ps(4915.2))
    return {"settings": "4915.2 MSPS · 11 TONES · NO NOISE TO SPEAK OF",
            "x": {"label": "true skew, samples", "min": -0.5, "max": 0.5}, "y": {"label": "error, ps", "min": -10, "max": 10},
            "series": [{"name": "three-point parabola", "x": r(fr, 2), "y": r(p, 3), "style": "line"},
                       {"name": "phase of the cross spectrum", "x": r(fr, 2), "y": r(c, 3), "style": "line", "dash": True}]}


def repeatability():
    """Module 4: a marginal board over 500 power-ups, with MTS."""
    res = mm.power_ups(OPEN, mm.Board(arrival_ps=1660), boots=500, seed=1)
    rng = np.random.default_rng(2)
    y = res.skew[:, 2] * 250.0 + 7.5 + rng.normal(0, 0.4, 500)
    return {"settings": "4000 MSPS · MTS ON · 500 POWER-UPS",
            "x": {"label": "power-up", "min": 1, "max": 500}, "y": {"label": "skew of tile 2 against tile 0, ps", "min": -2500, "max": 2500},
            "series": [{"name": "tile 2", "x": list(range(1, 501)), "y": r(y, 1), "style": "points"}]}


FIGURES = {"captures": captures, "start-ups": start_ups, "phase-log": phase_log, "capture-window": capture_window,
           "phase-lines": phase_lines, "noise-limit": noise_limit, "parabola-bias": parabola_bias, "repeatability": repeatability}


if __name__ == "__main__":
    for name, make in FIGURES.items():
        path = HERE / f"{name}.json"
        path.write_text(json.dumps(make(), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print(path.name, path.stat().st_size)
