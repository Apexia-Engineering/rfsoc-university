# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Figures for 120 modules 1 to 5. Run from anywhere: python3 figures/make_figures_a.py

Every curve comes from a function that a lab tests, so a figure and its lab cannot disagree.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LABS = HERE.parent / "labs"
sys.path[:0] = [str(LABS / "gpio-blinky"), str(LABS / "clk-meter")]

import plclk  # noqa: E402
import rates  # noqa: E402


def save(name: str, fig: dict) -> None:
    (HERE / f"{name}.json").write_text(json.dumps(fig, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(name, sum(len(s["y"]) for s in fig.get("series", [])), "points")


def brightness() -> None:
    """How bright an LED looks against how long it is on."""
    duty = [round(i / 200, 4) for i in range(201)]
    save("m02-brightness", {
        "settings": "CIE 1976 LIGHTNESS · LED ALWAYS ON = 100",
        "x": {"label": "On for, % of the time", "min": 0, "max": 100},
        "y": {"label": "Looks, 0 to 100", "min": 0, "max": 100},
        "series": [{"name": "what the eye makes of it", "x": [round(100 * d, 2) for d in duty],
                    "y": [round(rates.lightness(d), 2) for d in duty]},
                   {"name": "if the eye were a power meter", "x": [0, 100], "y": [0, 100], "dash": True}],
        "marks": [{"x": 18.4, "y": 50, "label": "18.4 %"}, {"x": 50, "y": 76.1, "label": "50 %"}],
    })


def pl_clocks() -> None:
    """The nearest frequency the processor can make, against the one you ask for."""
    want = [90 + i for i in range(0, 431)]
    rf = [122.88, 153.6, 245.76, 307.2, 491.52]
    save("m05-pl-clocks", {
        "settings": "I/O PLL AT 1,500 MHZ · TWO 6-BIT DIVIDERS",
        "x": {"label": "Requested, MHz", "min": 90, "max": 520},
        "y": {"label": "Nearest the PS can make, MHz", "min": 90, "max": 520},
        "series": [{"name": "what you get", "x": want, "y": [round(plclk.nearest(f)[0], 3) for f in want], "style": "step"},
                   {"name": "what you asked for", "x": [90, 520], "y": [90, 520], "dash": True}],
        "marks": [{"x": f, "y": round(plclk.nearest(f)[0], 2), "label": f"{f:g}"} for f in rf],
    })


if __name__ == "__main__":
    brightness()
    pl_clocks()
