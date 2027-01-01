#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Figures for 140 modules 1 to 7. Each comes from a lab's model or its saved measurements.

    python3 figures/make_figures_a.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LABS = HERE.parent / "labs"
sys.path[:0] = [str(LABS / d) for d in ("pragmas", "stream-depth")]
import hazard  # noqa: E402
import rate  # noqa: E402


def save(name: str, fig: dict) -> None:
    (HERE / f"{name}.json").write_text(json.dumps(fig, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")
    print(name, sum(len(s["y"]) for s in fig["series"]), "points")


def r(a, digits: int = 2) -> list[float]:
    return [round(float(v), digits) for v in a]


def partition() -> None:
    """Module 4: one array as registers, from labs/pragmas/partition_cost.json."""
    table = json.loads((LABS / "pragmas" / "partition_cost.json").read_text())
    depth = [row["depth"] for row in table["rows"]]
    save("a-partition-cost", {
        "settings": "16-BIT WORDS · ONE READ AND ONE WRITE PER CLOCK · YOSYS, ULTRASCALE+",
        "x": {"label": "Words in the array", "min": 0, "max": 260},
        "y": {"label": "Flip-flops or LUTs", "min": 0, "max": 4400},
        "series": [{"name": "Registers: flip-flops", "x": depth, "y": [row["registers"]["ff"] for row in table["rows"]]},
                   {"name": "Registers: LUTs", "x": depth, "y": [row["registers"]["lut"] for row in table["rows"]], "dash": True},
                   {"name": "Memory: LUTs", "x": depth, "y": [row["memory"]["lut"] for row in table["rows"]]}],
        "marks": [{"x": 256, "y": 0, "label": "one 18 Kb block RAM"}],
    })


def lost_counts() -> None:
    """Module 4: the histogram of a slow sine, as it is and as the pipeline counts it."""
    x = hazard.signals()["slow sine"]
    save("a-hazard", {
        "settings": "4096 SAMPLES · 256 BINS · II 1 · READ AND WRITE ONE CLOCK APART",
        "x": {"label": "Value", "min": 20, "max": 236},
        "y": {"label": "Count", "min": 0, "max": 140},
        "series": [{"name": "True counts", "x0": 0, "dx": 1, "y": np.bincount(x, minlength=256).tolist(), "style": "step"},
                   {"name": "What the pipeline counts", "x0": 0, "dx": 1, "y": hazard.pipeline(x).tolist(), "style": "step"}],
    })


def cosine() -> None:
    """Module 5: a cosine of amplitude 1.0 stored in ap_fixed<16,1>, by default and with AP_SAT."""
    n, period = 4096, 64
    exact = np.floor(np.cos(2 * np.pi * np.arange(n) / period) * 2**15 + 1e-9).astype(np.int64)  # AP_TRN rounds down
    wrapped = ((exact + 2**15) % 2**16 - 2**15) / 2**15
    clamped = np.clip(exact, -(2**15), 2**15 - 1) / 2**15
    save("a-cosine-wrap", {
        "settings": "ap_fixed<16,1> · AMPLITUDE 1.0 · 64 SAMPLES PER CYCLE",
        "x": {"label": "Sample", "min": 0, "max": 140},
        "y": {"label": "Value", "min": -1.15, "max": 1.15},
        "series": [{"name": "AP_WRAP, the default", "x0": 0, "dx": 1, "y": r(wrapped[:141], 4)},
                   {"name": "AP_SAT", "x0": 0, "dx": 1, "y": r(clamped[:141], 4), "dash": True}],
    })
    w = np.hanning(n + 1)[:n]
    series = []
    for name, y in (("AP_WRAP, the default", wrapped), ("AP_SAT", clamped)):
        db = 20 * np.log10(np.maximum(np.abs(np.fft.rfft(y * w)) * 2 / w.sum(), 1e-7))
        db[0] -= 6.02  # 0 Hz has no mirror image to share its level with
        series.append({"name": name, "x0": 0, "dx": 1 / n, "y": r(np.maximum(db, -140), 1)})
    print("   harmonics with AP_WRAP:", series[0]["y"][2 * n // period], "dBFS; highest with AP_SAT:",
          max(series[1]["y"][k * n // period] for k in range(2, 32)))
    save("a-cosine-spectrum", {
        "settings": "N 4096 · HANN · ap_fixed<16,1>",
        "x": {"label": "Frequency (cycles per sample)", "min": 0, "max": 0.5},
        "y": {"label": "Level (dBFS)", "min": -140, "max": 5},
        "series": series,
    })


def running_bias() -> None:
    """Module 5: 64 products added up in an accumulator that truncates, and in one that does not."""
    rng = np.random.default_rng(5)
    k = np.arange(64)
    h = np.rint(32768 / 64 * (1 - np.cos(2 * np.pi * (k + 0.5) / 64))).astype(np.int64)
    x = rng.integers(-32768, 32768, (2000, 64))
    exact = np.cumsum(x * h, axis=1) / 2**15
    cut = np.cumsum(np.floor(x * h / 2**15), axis=1)  # adding, then cutting the same 15 bits every time
    err = cut - exact
    save("a-acc-bias", {
        "settings": "2000 SUMS · 64 TAPS · ACCUMULATOR WITH 15 BITS AFTER THE POINT",
        "x": {"label": "Products added so far", "min": 1, "max": 64},
        "y": {"label": "Error (steps of 2^-15)", "min": -36, "max": 4},
        "series": [{"name": "Mean error", "x0": 1, "dx": 1, "y": r(err.mean(axis=0))},
                   {"name": "One of the sums", "x0": 1, "dx": 1, "y": r(err[0]), "dash": True},
                   {"name": "Accumulator with 30 bits after the point", "x0": 1, "dx": 1, "y": [0.0] * 64}],
    })


def depth() -> None:
    """Module 5: speed of remove_mean against the depth of its waiting stream."""
    d = list(range(40, 129))
    save("a-stream-depth", {
        "settings": "BLOCKS OF 64 · ONE SAMPLE PER CLOCK AT BEST",
        "x": {"label": "Depth of the stream", "min": 40, "max": 128},
        "y": {"label": "Samples per clock", "min": 0, "max": 1.1},
        "series": [{"name": f"average needs {lat} clocks to finish", "x": d, "y": r([rate.run(k, lat)[0] for k in d], 3), "style": "step", "dash": lat > 6}
                   for lat in (6, 30)],
        "marks": [{"x": 64, "y": 0, "label": "below 64 it stops"}],
    })


if __name__ == "__main__":
    partition()
    lost_counts()
    cosine()
    running_bias()
    depth()
