# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Figures for F6 modules 1 to 8. Everything here is arithmetic or published data; nothing is random.

    python figures/make_figures_a.py             write every JSON file in this folder
    python figures/make_figures_a.py levels pfd  only the ones named
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def write(name: str, data: dict) -> None:
    (HERE / f"{name}.json").write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {name}.json")


# The fixed part of every register-to-register path, in ns: clock to Q 0.08, one wire 0.20,
# setup 0.03, uncertainty 0.035, skew 0.05. The same numbers as labs/sta.py.
OVERHEAD = 0.08 + 0.20 + 0.03 + 0.035 + 0.05


def levels() -> None:
    """Highest clock against logic levels, for three costs of one level."""
    n = list(range(0, 21))
    series = []
    for cost, name in ((0.25, "0.25 ns a level: short wires"), (0.35, "0.35 ns a level: the course's model"), (0.50, "0.50 ns a level: long wires")):
        series.append({"name": name, "x": n, "y": [round(1000 / (OVERHEAD + k * cost), 1) for k in n], "style": "line"})
    write("levels-fmax", {
        "settings": "ONE PATH · FIXED PART 0.395 NS · ARITHMETIC",
        "x": {"label": "Logic levels (LUTs) between two registers", "min": 0, "max": 20},
        "y": {"label": "Highest clock (MHz)", "min": 50, "max": 2600, "log": True, "ticks": [100, 200, 307.2, 500, 1000, 2000]},
        "series": series,
        "lines": [{"y": 667, "label": "Clock buffer limit, -1 grade: 667 MHz"}, {"y": 307.2, "label": "307.2 MHz"}],
    })


# Clocking Wizard results saved in published RFSoC and UltraScale+ designs:
# input MHz, M, D, O, output jitter ps, phase error ps, where.
WIZARDS = [
    (300.0, 120.125, 30, 3.875, 177.750, 352.538, "RFSoC-PYNQ base, RFSoC 4x2"),
    (300.0, 96.0, 25, 3.75, 190.335, 375.294, "rfsoc_sam, ZCU208"),
    (100.0, 56.0, 5, 4.375, 189.830, 303.392, "rfsoc_sam, ZCU111"),
    (200.0, 24.0, 5, 3.125, 145.255, 196.976, "rfsoc_sam, RFSoC 4x2"),
    (200.0, 28.0, 5, 4.375, 133.468, 176.321, "rfsoc_sam, RFSoC 2x2"),
    (200.0, 6.0, 1, 6.0, 92.799, 82.655, "RFSoC-PYNQ base, RFSoC 4x2"),
    (614.4, 5.875, 3, 5.875, 90.348, 80.725, "QICK, RFSoC 4x2"),
    (256.0, 4.75, 1, 2.375, 73.505, 77.298, "QICK, ZCU111"),
    (384.0, 3.125, 1, 6.25, 85.472, 73.069, "QICK, ZCU111"),
    (500.0, 3.0, 1, 3.0, 68.289, 66.020, "RFSoC-MTS, ZCU208"),
]


def pfd() -> None:
    """Jitter and phase error of real clocking wizards against the phase detector frequency."""
    rows = sorted((fin / d, jit, pe) for fin, _m, d, _o, jit, pe, _w in WIZARDS)
    x = [round(r[0], 2) for r in rows]
    write("wizard-pfd", {
        "settings": "MMCME4 · 10 CLOCKING WIZARDS FROM PUBLISHED DESIGNS",
        "x": {"label": "Phase detector frequency, input / D (MHz)", "log": True, "min": 8, "max": 600, "ticks": [10, 20, 40, 100, 200, 500]},
        "y": {"label": "ps", "min": 0, "max": 400},
        "series": [
            {"name": "Phase error", "x": x, "y": [r[2] for r in rows], "style": "points"},
            {"name": "Output jitter, peak to peak", "x": x, "y": [r[1] for r in rows], "style": "points"},
        ],
        "marks": [{"x": 12.0, "y": 375.294, "label": "300 to 307.2 MHz, D = 25"}, {"x": 40.0, "y": 196.976, "label": "200 to 307.2 MHz, D = 5"}],
    })


FIGURES = {"levels": levels, "pfd": pfd}

if __name__ == "__main__":
    for name in sys.argv[1:] or FIGURES:
        FIGURES[name]()
