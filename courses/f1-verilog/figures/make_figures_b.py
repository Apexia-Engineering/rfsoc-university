#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Figures for F1 modules 7 to 12.

    python3 courses/f1-verilog/figures/make_figures_b.py

mem-cost.json     LUTs of a 16-bit memory against depth (module 7), from Yosys
corner-odds.json  how likely random stimulus is to visit a corner (module 9), computed
uart-baud.json    bytes lost against baud rate error (module 12), simulated by labs/uart
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def save(name: str, fig: dict) -> None:
    (HERE / f"{name}.json").write_text(json.dumps(fig, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {name}.json")


def mem_cost() -> None:
    """LUTs as RAM plus LUTs as logic, for labs/memories/styles at W = 16. To measure them again:
    python3 map_report.py depths (clocked read), and f1map.cells() on async_read.sv."""
    depth = [16, 32, 64, 128, 256, 512, 1024, 2048, 4096]
    unclocked = [8, 8, 16, 32, 64, 128, 274, 532, 1085]
    clocked = [8, 8, 16, 32, 64, None, None, None, None]
    save("mem-cost", {
        "settings": "16-BIT WORDS · ONE PORT · ULTRASCALE+ · YOSYS",
        "x": {"label": "Depth (words)", "log": True, "min": 14, "max": 5000, "ticks": depth},
        "y": {"label": "LUTs", "log": True, "min": 4, "max": 2000, "ticks": [8, 16, 32, 64, 128, 256, 512, 1024]},
        "series": [
            {"name": "Read with no clock", "x": depth, "y": unclocked},
            {"name": "Clocked read", "x": depth, "y": clocked, "dash": True},
        ],
        "bands": [{"x0": 360, "x1": 5000, "label": "the clocked read is in block RAM"}],
    })


def corner_odds() -> None:
    n = np.logspace(0, 9, 181)
    series = []
    for name, p in (
        ("1 in 64: six particular valid bits in a row", 1 / 64),
        ("1 in 4,096: one particular 12-bit sample", 2.0**-12),
        ("1 in 16.8 million: two such samples in a row", 2.0**-24),
    ):
        y = -np.expm1(n * np.log1p(-p))
        series.append({"name": name, "x": [float(f"{v:.5g}") for v in n], "y": [round(float(v), 5) for v in y]})
    save("corner-odds", {
        "settings": "UNIFORM RANDOM STIMULUS · COMPUTED",
        "x": {"label": "Random tries", "log": True, "min": 1, "max": 1e9},
        "y": {"label": "Chance of at least one hit", "min": 0, "max": 1.05, "ticks": [0, 0.25, 0.5, 0.75, 1]},
        "series": series,
    })


if __name__ == "__main__":
    mem_cost()
    corner_odds()
