#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Draw the data for the plots on /capstone: run from anywhere, writes JSON next to itself.

    python3 figures/make_figures.py
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "model"))
import acceptance  # noqa: E402
import spectrum_model as model  # noqa: E402

STRIP = "CF 1228.8 MHz · SPAN 307.2 MHz · RBW 112.5 kHz"


def levels(avg, lo, hi):
    s = model.spectrum(avg)
    keep = (s.mhz >= lo) & (s.mhz <= hi)
    y = [None if not np.isfinite(v) else round(float(v), 1) for v in s.dbfs[keep]]
    return {"x0": round(float(s.mhz[keep][0]), 4), "dx": model.FS / model.NFFT, "y": y}


def averaging():
    """The same scene with 1 frame and with 256: the floor calms down and stays where it is."""
    scene = [(1300.0, 0.25), (1270.0, 10 ** (-98 / 20))]
    i, q = model.simulate(scene, model.NFFT * 256, seed=11)
    one, many = model.measure(i, q, 0), model.measure(i, q, 8)
    return {
        "settings": STRIP + " · AVG 1 AND 256",
        "x": {"label": "RF frequency (MHz)", "min": 1258, "max": 1310},
        "y": {"label": "Level (dBFS)", "min": -125, "max": 0},
        "series": [{"name": "1 frame", **levels(one, 1258, 1310)},
                   {"name": "256 frames", **levels(many, 1258, 1310)}],
        "marks": [{"x": 1270.0, "y": -96, "label": "tone at −98 dBFS"}],
    }


def resolution():
    """Acceptance test 3: two tones 300 kHz apart."""
    cap = acceptance.simulate()
    return {
        "settings": STRIP + " · AVG 16",
        "x": {"label": "RF frequency (MHz)", "min": 1298.5, "max": 1301.5},
        "y": {"label": "Level (dBFS)", "min": -110, "max": -10},
        "series": [{"name": "two tones, 300 kHz apart", "style": "line", **levels(cap.power["two_tones"], 1298.5, 1301.5)}],
    }


if __name__ == "__main__":
    for make in (averaging, resolution):
        path = HERE / f"{make.__name__}.json"
        path.write_text(json.dumps(make(), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print(path.name, path.stat().st_size, "bytes")
