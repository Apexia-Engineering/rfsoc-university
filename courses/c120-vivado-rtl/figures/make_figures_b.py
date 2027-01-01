#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Rebuild the figures of 120 modules 6 to 10: python3 figures/make_figures_b.py

All data is simulated with the labs' own code and seeded, so the files do not change from run to
run. Needs NumPy.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LABS = HERE.parent / "labs"
for lab in ("stream-words", "dma-packets"):
    sys.path.insert(0, str(LABS / lab))
import gap_check  # noqa: E402
import word_errors as we  # noqa: E402


def thin(f, p, columns=1024):
    """Keep the largest value in each column, so narrow lines survive."""
    m = len(p) // columns
    return {"x0": round(float(f[0]), 3), "dx": round(float(f[m] - f[0]), 4),
            "y": [round(float(v), 1) for v in p[: m * columns].reshape(columns, m).max(axis=1)]}


def spectrum_trace(x):
    return thin(*we.spectrum(x))


def words_reversed():
    x = we.capture()
    return {"settings": "CF NCO · SPAN 2457.6 MHz · N 32768 · tone at +200 MHz, -12 dBFS",
            "x": {"label": "Offset from the NCO (MHz)"}, "y": {"label": "dBFS per bin", "min": -110, "max": 0},
            "series": [{"name": "right order", **spectrum_trace(x), "style": "line", "dash": True},
                       {"name": "samples reversed in each word", **spectrum_trace(we.ERRORS["reversed"](x)), "style": "line"}]}


def words_iq():
    x = we.capture()
    return {"settings": "CF NCO · SPAN 2457.6 MHz · N 32768 · tone at +200 MHz, -12 dBFS",
            "x": {"label": "Offset from the NCO (MHz)"}, "y": {"label": "dBFS per bin", "min": -110, "max": 0},
            "series": [{"name": "I and Q swapped", **spectrum_trace(we.ERRORS["swapped"](x)), "style": "line"},
                       {"name": "Q one sample late", **spectrum_trace(we.ERRORS["late q"](x)), "style": "line", "dash": True}]}


def one_beat_lost():
    n = 32768
    good, bad = gap_check.simulated(n, lost_at=None), gap_check.simulated(n)
    near = lambda x: (lambda f, p: (f[(f > 161) & (f < 181)], p[(f > 161) & (f < 181)]))(*we.spectrum(x))  # noqa: E731
    out = []
    for name, x, dash in (("complete capture", good, True), ("one beat of 8 samples missing", bad, False)):
        f, p = near(x)
        out.append({"name": name, "x0": round(float(f[0]), 4), "dx": round(float(f[1] - f[0]), 4),
                    "y": [round(float(v), 1) for v in p], "style": "line", "dash": dash})
    return {"settings": "SPAN 20 MHz · N 32768 · HANN · tone at 171.3 MHz, -12 dBFS",
            "x": {"label": "Offset from the NCO (MHz)"}, "y": {"label": "dBFS per bin", "min": -110, "max": 0}, "series": out}


FIGURES = {"words-reversed": words_reversed, "words-iq": words_iq, "one-beat-lost": one_beat_lost}

if __name__ == "__main__":
    for name, make in FIGURES.items():
        (HERE / f"{name}.json").write_text(json.dumps(make(), separators=(",", ":")) + "\n", encoding="utf-8")
        print(name)
