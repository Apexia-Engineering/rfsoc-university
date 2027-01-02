#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Figures for F6 modules 9 to 16. Every one is computed or simulated here, with fixed seeds.

    python courses/f6-fpga-engineering/figures/make_figures_b.py

settle-sweep.json needs Icarus Verilog, because it runs the lab's own simulation.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LABS = HERE.parent / "labs"
for lab in ("mtbf", "setup-hold"):
    sys.path.insert(0, str(LABS / lab))
import mtbf  # noqa: E402
import sweep  # noqa: E402


def r(x, n=4) -> list:
    return [None if v is None or not math.isfinite(v) else round(float(v), n) for v in x]


def save(name: str, data: dict) -> None:
    (HERE / f"{name}.json").write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")
    print(name, sum(len(s["y"]) for s in data.get("series", [])), "points")


# ------------------------------------------------------------------ module 9
def mtbf_settling() -> None:
    """MTBF against settling time, for the three supply voltages XAPP094 measured."""
    t = np.linspace(0, 3, 61)
    year = math.log10(mtbf.YEAR)
    series = [{"name": f"tau {tau} ps ({v} V)", "x": r(t, 3), "y": r([mtbf.log10_mtbf_s(x, 307.2, 10, tau / 1000) - year for x in t], 3), "dash": tau != 36.8}
              for tau, v in ((28.0, "1.65"), (36.8, "1.50"), (42.9, "1.35"))]
    t3, t9 = mtbf.settling_for(3.13 * 86400, 307.2, 10), mtbf.settling_for(1e9 * mtbf.YEAR, 307.2, 10)
    save("mtbf-settling", {
        "settings": "CLOCK 307.2 MHz · DATA 10 M CHANGES/S · WINDOW 100 ps",
        "x": {"label": "Time the output has to settle (ns)", "min": 0, "max": 3},
        "y": {"label": "log10 of MTBF in years", "min": -14, "max": 24},
        "series": series,
        "marks": [{"x": round(t3, 3), "y": round(math.log10(3.13 / 365.25), 2), "label": "3 days"}, {"x": round(t9, 3), "y": 9, "label": "a billion years"}],
        "lines": [{"y": 0, "label": "one year"}]})


def bad_rate() -> None:
    """Share of wrong samples of a free-running 8-bit count: drawn at random, and from the formula."""
    rng = np.random.default_rng(9)
    t_src, w = 10.0, np.array([0.005, 0.01, 0.015, 0.03, 0.05, 0.1, 0.2])
    n = 1_000_000
    out = []
    for win in w:
        hit = rng.random(n) < 2 * win / t_src
        count = rng.integers(0, 256, n)
        old, new = count, (count + 1) % 256
        pick = rng.integers(0, 256, n)                      # one coin per bit
        got = (old & ~pick) | (new & pick)
        out.append(float(np.mean(hit & (got != old) & (got != new))))
    save("bad-rate", {
        "settings": "SIMULATED · 8-BIT COUNT AT 100 MHz · 1,000,000 SAMPLES PER POINT",
        "x": {"label": "Capture window, each side of the edge (ps)", "min": 4, "max": 250, "log": True, "ticks": [5, 10, 20, 50, 100, 200]},
        "y": {"label": "Wrong samples (%)", "min": 0.02, "max": 3, "log": True},
        "series": [{"name": "simulated", "x": r(w * 1000, 1), "y": r(np.array(out) * 100, 5), "style": "points"},
                   {"name": "(2W / T) / 3", "x": r(w * 1000, 1), "y": r(2 * w / t_src / 3 * 100, 5), "dash": True}]})


def hourly() -> None:
    """A gain word rewritten every 100 s across a 3.255 ns clock with 90 ps between its bits."""
    rng = np.random.default_rng(24)
    hours = 24
    writes = np.arange(0, hours * 3600, 100.0)
    bad = writes[rng.random(writes.size) < 0.090 / 3.255] / 3600
    gaps = np.diff(bad) * 60
    print(f"  hourly: {bad.size} wrong words in {writes.size} writes, gaps {gaps.min():.0f} to {gaps.max():.0f} min, mean {hours * 60 / bad.size:.0f} min")
    print("  first times (h:mm):", ", ".join(f"{int(t)}:{int(t % 1 * 60):02d}" for t in bad[:12]))
    save("hourly-bug", {
        "settings": "SIMULATED · 24 HOURS · ONE WRITE EVERY 100 s",
        "x": {"label": "Time since power-on (hours)", "min": 0, "max": 24},
        "y": {"label": "Wrong gain word (1 = seen)", "min": 0, "max": 1.2, "ticks": [0, 1]},
        "series": [{"name": "wrong word", "x": r(bad, 3), "y": [1] * bad.size, "style": "stem"}], "aspect": 3.2})


# ------------------------------------------------------------------ module 10
def debounce() -> None:
    """One bouncing press, sampled every millisecond and filtered by eight equal looks."""
    rng = np.random.default_rng(10)
    t = np.arange(0, 40, 0.05)
    raw = np.zeros(t.size, int)
    edges = np.sort(rng.uniform(10, 15, 9))
    level, k = 0, 0
    for i, x in enumerate(t):
        while k < edges.size and x >= edges[k]:
            level ^= 1
            k += 1
        raw[i] = level if x < 15 else 1
    q, count, out = 0, 0, []
    for i in range(t.size):
        if i % 20 == 0:
            count = 0 if raw[i] == q else count + 1
            if count == 8:
                q, count = raw[i], 0
        out.append(q)
    save("debounce", {
        "settings": "SIMULATED · LOOK EVERY 1 ms · 8 LOOKS MUST AGREE",
        "x": {"label": "Time (ms)", "min": 0, "max": 40},
        "y": {"label": "Level (two traces)", "min": -0.2, "max": 2.7, "ticks": []},
        "series": [{"name": "pin", "x0": 0, "dx": 0.05, "y": r(raw * 0.9 + 1.5, 2), "style": "step"},
                   {"name": "after the filter", "x0": 0, "dx": 0.05, "y": r(np.array(out) * 0.9, 2), "style": "step"}], "aspect": 2.8})


def i2c_rise() -> None:
    """An I2C line let go at t = 0: 3.3 V through a resistor into 150 pF."""
    t = np.linspace(0, 2000, 201)
    c = 150e-12
    series = []
    for res in (1500, 2200, 4700, 10000):
        series.append({"name": f"{res / 1000:g} k", "x": r(t, 0), "y": r(3.3 * (1 - np.exp(-t * 1e-9 / (res * c))), 3)})
        print(f"  {res} ohm: rise 30 to 70 % {math.log(0.7 / 0.3) * res * c * 1e9:.0f} ns, low current {(3.3 - 0.4) / res * 1000:.2f} mA")
    save("i2c-rise", {
        "settings": "3.3 V · 150 pF · LINE RELEASED AT 0",
        "x": {"label": "Time (ns)", "min": 0, "max": 2000}, "y": {"label": "Line voltage (V)", "min": 0, "max": 3.5},
        "series": series, "lines": [{"y": 2.31, "label": "70 %, reads as 1"}, {"y": 0.99, "label": "30 %, reads as 0"}]})


# ------------------------------------------------------------------ module 11
def settle_sweep() -> None:
    """Wrong bits against the clock period, from the lab's simulation of two paths."""
    periods = [2.6, 2.7, 2.8, 2.84, 2.88, 3.0, 3.255, 4, 5, 7, 10, 20, 50, 100, 300, 1000]
    series = [{"name": n, "x": periods, "y": r([sweep.wrong_bits(p, *sweep.PATHS[k]) for p in periods], 1), "dash": k == "slow path"}
              for k, n in (("slow path", "setup fails below 2.87 ns"), ("fast path", "hold fails by 0.08 ns"))]
    save("settle-sweep", {
        "settings": "SIMULATED · THREE FLIP-FLOPS · 1,000 BITS PER POINT",
        "x": {"label": "Clock period (ns)", "min": 2.5, "max": 1000, "log": True, "ticks": [3, 10, 30, 100, 300, 1000]},
        "y": {"label": "Wrong bits (%)", "min": 0, "max": 80}, "series": series})


# ------------------------------------------------------------------ module 12
def eye_scan() -> None:
    """A DDR bit of 2 ns with 60 ps rms of jitter, sampled at every delay setting."""
    rng = np.random.default_rng(12)
    n, ui, sigma = 20000, 2000.0, 60.0
    bits = rng.integers(0, 2, n + 2)
    delay = np.arange(0, 2001, 50.0)
    ber = []
    for d in delay:
        left = rng.normal(0, sigma, n)                      # where this bit's start and end really fall
        right = ui + rng.normal(0, sigma, n)
        got = np.where(d < left, bits[:n], np.where(d >= right, bits[2:], bits[1:-1]))
        ber.append(np.mean(got != bits[1:-1]))
    good = delay[np.array(ber) == 0]
    print(f"  eye: no errors from {good[0]:.0f} to {good[-1]:.0f} ps, middle {good.mean():.0f} ps")
    save("eye-scan", {
        "settings": "SIMULATED · 500 Mb/s DDR · 60 ps RMS JITTER · 20,000 BITS PER POINT",
        "x": {"label": "Clock edge after the start of the bit (ps)", "min": 0, "max": 2000},
        "y": {"label": "Wrong bits (%)", "min": 0, "max": 30},
        "series": [{"name": "error rate", "x": r(delay, 0), "y": r(np.array(ber) * 100, 3), "style": "line"}],
        "bands": [{"x0": float(good[0]), "x1": float(good[-1]), "label": "no errors"}]})


if __name__ == "__main__":
    for make in (mtbf_settling, bad_rate, hourly, debounce, i2c_rise, settle_sweep, eye_scan):
        make()
