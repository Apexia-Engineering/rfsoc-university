#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Rebuild every figure in S5: python3 figures/make_figures.py. Needs NumPy.

clock-estimate.json: the bias of casperfpga's estimate_fpga_clock(). The line is arithmetic. The
points were recorded with the real casperfpga (py38 branch, Python 3.8) reading the simulated board
of labs/sim-board on the same computer, with a fixed delay added to each read.
counter-wrap.json: computed.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CLK = 245.76
# delay added to each read in ms: five estimates in MHz, as printed
RECORDED = {
    0: [248.145, 246.93, 246.909, 246.669, 246.439],
    5: [248.317, 247.562, 247.103, 247.237, 246.634],
    10: [250.192, 247.185, 250.646, 249.745, 249.382],
    20: [248.526, 248.591, 249.248, 248.741, 249.197],
    40: [251.192, 252.299, 252.233, 252.38, 251.054],
    80: [256.227, 256.486, 255.87, 256.172, 256.769],
}


def save(name: str, fig: dict) -> None:
    (HERE / f"{name}.json").write_text(json.dumps(fig, separators=(",", ":")) + "\n", encoding="utf-8")


def clock_estimate() -> None:
    ms = np.array([0, 100])
    save("clock-estimate", {
        "settings": "TRUE CLOCK 245.76 MHz · SLEEP 2.0 s · SIMULATED BOARD",
        "x": {"label": "Delay added to each read (ms)", "min": -2, "max": 90},
        "y": {"label": "Error of the estimate (%)", "min": -2, "max": 6},
        "series": [
            {"name": "delay / 2 s", "x": ms.tolist(), "y": (ms / 2000 * 100).tolist(), "style": "line"},
            {"name": "casperfpga's estimate", "x": [d for d, v in RECORDED.items() for _ in v],
             "y": [round((x / CLK - 1) * 100, 3) for v in RECORDED.values() for x in v], "style": "points"},
        ],
        "lines": [{"y": round((245.76 / 250 - 1) * 100, 2), "label": "245.76 read, 250 expected"}],
    })


def counter_wrap() -> None:
    wrap = 2**32 / (CLK * 1e6)
    t, y = [0.0], [0.0]
    for k in range(1, 4):                                         # straight ramps: two points each
        end = min(k * wrap, 45.0)
        t += [end, end]
        y += [(end - (k - 1) * wrap) / wrap * 2**32 / 1e9, 0.0]
        if end == 45.0:
            t.pop(), y.pop()
    reads = [6.0, 14.0, 22.0]
    save("counter-wrap", {
        "settings": "32-BIT COUNTER · 245.76 MHz · WRAPS EVERY 17.48 s",
        "x": {"label": "Seconds since the counter started", "min": 0, "max": 45},
        "y": {"label": "sys_clkcounter (billions)", "min": 0, "max": 4.6},
        "series": [
            {"name": "the counter", "x": [round(v, 3) for v in t], "y": [round(v, 4) for v in y], "style": "line"},
            {"name": "three reads, 8 s apart", "x": reads, "y": [round(r % wrap / wrap * 2**32 / 1e9, 4) for r in reads], "style": "points"},
        ],
    })


if __name__ == "__main__":
    clock_estimate()
    counter_wrap()
