#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Figures for F4 modules 7 to 11, written as JSON for <Plot>. All data here is simulated.

    python3 make_figures_b.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LABS = HERE.parent / "labs"
for lab in ("mixer", "filter-model", "latency", "ssr", "ddc"):
    sys.path.insert(0, str(LABS / lab))

import ddc_model as ddc  # noqa: E402
import design_fir  # noqa: E402
import iq  # noqa: E402
import make_mem  # noqa: E402
import report  # noqa: E402
import ssr  # noqa: E402


def save(name: str, fig: dict) -> None:
    (HERE / f"{name}.json").write_text(json.dumps(fig, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(name, sum(len(s["y"]) for s in fig["series"]), "points")


def r(v, digits: int = 2) -> list[float]:
    return [round(float(x), digits) for x in np.asarray(v)]


def thin(f: np.ndarray, y: np.ndarray, groups: int = 1024) -> tuple[np.ndarray, np.ndarray]:
    """Keep the highest point of each group, as a spectrum analyzer's peak detector does."""
    n = len(y) // groups
    yy = np.asarray(y)[: n * groups].reshape(groups, n)
    k = yy.argmax(axis=1) + np.arange(groups) * n
    return np.asarray(f)[k], np.asarray(y)[k]


# ---------------------------------------------------------------- module 7
def mirror() -> None:
    f, s = thin(*iq.spectrum(iq.FAULTS["swap"](iq.healthy())))
    save("m07-mirror", {
        "settings": "COMPLEX 307.2 MSPS · N 4096 · RBW 112.5 kHz · SIMULATED",
        "x": {"label": "Offset from the centre (MHz)", "min": -153.6, "max": 153.6},
        "y": {"label": "dBFS", "min": -120, "max": 0},
        "series": [{"x": r(f), "y": r(s, 1)}],
    })


def image_rejection() -> None:
    phase = np.geomspace(0.05, 20, 80)
    save("m07-image-rejection", {
        "settings": "FROM THE FORMULA ON THIS PAGE",
        "x": {"label": "Phase error (degrees)", "log": True, "min": 0.05, "max": 20, "ticks": [0.1, 1, 10]},
        "y": {"label": "Image rejection (dB)", "min": 10, "max": 70},
        "series": [{"name": f"gain error {g} dB", "x": r(phase, 3), "y": r([iq.image_rejection_db(g, p) for p in phase])} for g in (0, 0.1, 0.5, 1)],
    })


def rejection_shape() -> None:
    f = np.linspace(2, 140, 70)
    late = 20 * np.log10(1 / np.tan(np.pi * f / 307.2))
    save("m07-rejection-shape", {
        "settings": "COMPLEX 307.2 MSPS · FROM THE FORMULAS ON THIS PAGE",
        "x": {"label": "Tone offset from the centre (MHz)", "min": 0, "max": 140},
        "y": {"label": "Image rejection (dB)", "min": -25, "max": 45},
        "series": [
            {"name": "gain 0.5 dB, phase 3 degrees", "x": r(f), "y": r([iq.image_rejection_db(0.5, 3.0)] * len(f))},
            {"name": "Q one sample late", "x": r(f), "y": r(late)},
        ],
    })


# ---------------------------------------------------------------- module 8
def word_lengths() -> None:
    from scipy import signal

    h = design_fir.design()
    f = np.linspace(0, 153.6, 1025)
    series = []
    for name, taps in (
        ("floating point", h),
        ("12 bits, 12 fraction", design_fir.quantize(h, 12, 12) / 2.0**12),
    ):
        series.append({"name": name, "x": r(f), "y": r(np.maximum(20 * np.log10(np.abs(signal.freqz(taps, worN=f, fs=307.2)[1]) + 1e-9), -110), 1)})
    save("m08-word-lengths", {
        "settings": "65 TAPS · 307.2 MSPS · CALCULATED FROM THE COEFFICIENTS",
        "x": {"label": "Frequency (MHz)", "min": 0, "max": 153.6},
        "y": {"label": "Gain (dB)", "min": -110, "max": 5},
        "series": series,
        "bands": [{"x0": 0, "x1": 61.44, "label": "passband"}, {"x0": 76.8, "x1": 153.6, "label": "stopband"}],
        "lines": [{"y": -70, "label": "stopband spec, 70 dB"}],
    })


# ---------------------------------------------------------------- module 9
def impulse() -> None:
    h = design_fir.design()
    y = np.concatenate([np.zeros(4), h, np.zeros(7)])
    save("m09-impulse", {
        "settings": "65 TAPS, 4 PIPELINE REGISTERS · ONE SAMPLE PER CLOCK · SIMULATED",
        "x": {"label": "Clocks after the impulse went in", "min": 0, "max": 76},
        "y": {"label": "Output (input = 1)", "min": -0.15, "max": 0.5},
        "series": [{"x0": 0, "dx": 1, "y": r(y, 5), "style": "stem"}],
        "marks": [{"x": 36, "y": round(float(h.max()), 4), "label": "largest output, clock 36"}],
    })


# ---------------------------------------------------------------- module 10
def lanes() -> None:
    f, s = thin(*ssr.spectrum(ssr.scramble(ssr.tone(600.0), list(range(7, -1, -1)))))
    save("m10-lanes-reversed", {
        "settings": "COMPLEX 2457.6 MSPS · 8 SAMPLES PER CLOCK · N 4096 · SIMULATED",
        "x": {"label": "Offset from the centre (MHz)", "min": -1228.8, "max": 1228.8},
        "y": {"label": "dBFS", "min": -110, "max": 0},
        "series": [{"x": r(f, 1), "y": r(s, 1)}],
    })


def lane_sensitivity() -> None:
    tones = np.geomspace(1, 1200, 120)

    def unwanted(order: list[int]) -> list[float]:
        """Strongest line that is not where the tone was sent."""
        return [max(db for at, db in ssr.predicted(order, t) if abs(at - t) > 1) for t in tones]

    save("m10-lane-sensitivity", {
        "settings": "COMPLEX 2457.6 MSPS · 8 SAMPLES PER CLOCK · FROM THE FORMULA ON THIS PAGE",
        "x": {"label": "Tone offset from the centre (MHz)", "log": True, "min": 1, "max": 1200, "ticks": [1, 10, 100, 1000]},
        "y": {"label": "Strongest wrong line (dB below the tone sent)", "min": -80, "max": 5},
        "series": [
            {"name": "all 8 lanes reversed", "x": r(tones), "y": r(unwanted(list(range(7, -1, -1))))},
            {"name": "lanes 0 and 1 swapped", "x": r(tones), "y": r(unwanted([1, 0, 2, 3, 4, 5, 6, 7]))},
        ],
    })


# ---------------------------------------------------------------- module 11
def chain() -> None:
    h = ddc.read_mem("fir_coefs.mem", ddc.COEF_W)
    h = np.concatenate([h, h[-2::-1]]) / 2.0 ** (ddc.COEF_W - 1)
    f = np.linspace(0, 57.6, 1153)
    db = lambda g: r(np.maximum(20 * np.log10(g + 1e-9), -130), 1)  # noqa: E731
    fir, cic = make_mem.response(h, f, make_mem.FS_FIR), make_mem.cic_response(f)
    save("m11-chain", {
        "settings": "CIC 6 STAGES, BY 8 · FIR 31 TAPS AT 38.4 MSPS · CALCULATED FROM THE COEFFICIENTS",
        "x": {"label": "Distance from the tuned frequency (MHz)", "min": 0, "max": 57.6},
        "y": {"label": "Gain (dB)", "min": -130, "max": 10},
        "series": [
            {"name": "whole chain", "x": r(f), "y": db(fir * cic)},
            {"name": "CIC alone", "x": r(f), "y": db(cic), "dash": True},
            {"name": "FIR alone", "x": r(f), "y": db(fir), "dash": True},
        ],
        "bands": [{"x0": 0, "x1": 7.68, "label": "wanted"}, {"x0": 11.52, "x1": 26.88, "label": "folds in"}, {"x0": 30.72, "x1": 46.08, "label": "folds in"}],
        "lines": [{"y": -70, "label": "spec, 70 dB"}],
    })


def output_spectrum() -> None:
    lo = 70.123e6
    f, d = report.run(-1.0, lo + 427 * report.FS_OUT / report.N, lo)
    f, d = thin(f, np.maximum(d, -130))
    save("m11-output", {
        "settings": "LO 70.123 MHz · OUTPUT 19.2 MSPS · N 4096 · TONE IN −1 dBFS · SIMULATED, BIT-TRUE",
        "x": {"label": "Offset from the LO (MHz)", "min": -9.6, "max": 9.6},
        "y": {"label": "dBFS", "min": -130, "max": 0},
        "series": [{"x": r(f, 3), "y": r(d, 1)}],
    })


if __name__ == "__main__":
    for make in (mirror, image_rejection, rejection_shape, word_lengths, impulse, lanes, lane_sensitivity, chain, output_spectrum):
        make()
