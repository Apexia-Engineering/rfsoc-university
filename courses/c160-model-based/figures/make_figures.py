#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Rebuild every figure in course 160: python3 figures/make_figures.py

Everything is simulated, seeded, and made with the labs' own code and the capstone's golden model.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LABS = HERE.parent / "labs"
sys.path[:0] = [str(LABS / "fixed-point"), str(LABS / "capstone")]
import real_data as rd  # noqa: E402
import word_length as wl  # noqa: E402
from fxp import fit, shift_round, to_fixed  # noqa: E402

sm = wl.sm
N = sm.NFFT


def r(x, nd=3):
    return [round(float(v), nd) for v in np.asarray(x)]


def overflow() -> dict:
    """Sixty samples of square data through the 63-tap filter, around an overflow."""
    x = rd.signals()["square data, +0.8 or -0.8, 4 samples a bit"][:20000]
    h_int, _ = to_fixed(rd.lowpass(), rd.H)
    x_int, _ = to_fixed(x, rd.X)
    acc = shift_round(rd.filter_exact(x_int, h_int), 15, "Convergent")
    k = int(np.flatnonzero(acc > 32767)[0])
    part = slice(k - 28, k + 32)
    wrap, _ = fit(acc, rd.Y, "Wrap")
    sat, _ = fit(acc, rd.Y)
    n = list(range(part.start, part.stop))
    return {
        "settings": "63-TAP LOW-PASS · SQUARE DATA ±0.8 · OUTPUT sfix16_En15",
        "x": {"label": "Sample", "min": n[0], "max": n[-1]},
        "y": {"label": "Filter output, 1.0 is full scale", "min": -1.1, "max": 1.15},
        "series": [
            {"name": "Overflow wraps", "x": n, "y": r(wrap[part] / 2**15), "style": "line"},
            {"name": "Overflow saturates", "x": n, "y": r(sat[part] / 2**15), "style": "line", "dash": True},
        ],
        "lines": [{"y": 1.0, "label": "largest value the type holds"}],
    }


def columns(avg: np.ndarray, width: int = 8) -> tuple[np.ndarray, np.ndarray]:
    """Passband levels in display order, the mean power of every `width` bins; zeros drawn at -140."""
    s = sm.spectrum(avg)
    keep = s.passband
    f, p = s.mhz[keep], 10 ** (s.dbfs[keep] / 10)
    m = len(f) // width
    level = 10 * np.log10(np.maximum(p[: m * width].reshape(m, width).mean(axis=1), 1e-14))
    return f[: m * width].reshape(m, width).mean(axis=1), level


def word_length() -> dict:
    """The same 16 frames through the same FFT with 18 and with 24 data bits."""
    x = wl.windowed(16)
    series = []
    for bits, tw in ((24, 18), (18, 18)):
        y = np.abs(wl.fft_words(x, bits, tw)) ** 2
        avg = y.mean(axis=0) / (sm.coherent_gain() ** 2)
        f, level = columns(avg * (2.0**sm.DATA_FRAC * sm.coherent_gain()) ** 2 * 2.0**sm.AVG_FRAC)
        series.append({"name": f"{bits}-bit FFT data", "x": r(f, 2), "y": r(level, 1), "style": "line"})
    return {
        "settings": "CF 1228.8 MHz · SPAN 245.76 MHz · RBW 112.5 kHz · 16 AVERAGES",
        "x": {"label": "Frequency (MHz)", "min": 1106, "max": 1352},
        "y": {"label": "Level (dBFS per bin)", "min": -145, "max": 0},
        "series": series,
    }


def misframed(stray: int, amp: float = 0.25, seed: int = 5) -> tuple[float, float]:
    """Tone and floor in dBFS when the chain starts a frame `stray` zeros early: the frame holds
    those zeros and then the first N - stray samples. Checked against RTL: with N = 64 and 48 stray
    samples this gives the same -20.1136 dB as the simulated core."""
    i, q = sm.simulate([(1300.0, amp)], N, seed=seed)
    i, q = (np.concatenate([np.zeros(stray, np.int64), v])[:N] for v in (i, q))
    level = sm.to_dbfs(sm.measure(i, q))
    k = sm.mhz_to_bin(1300.0)
    away = np.ones(N, bool)
    away[(np.arange(-60, 61) + k) % N] = False
    return float(level.max()), float(10 * np.log10(np.mean(10 ** (level[away] / 10))))


def misframe() -> dict:
    stray = [0, 20, 40, 60, 80, 100, 125, 150, 175, 200, 250, *range(300, 3900, 100)]
    tone, floor = zip(*(misframed(m) for m in stray))
    return {
        "settings": "1300 MHz TONE AT −12.7 dBFS · 4096 BINS · NO AVERAGING",
        "x": {"label": "Stray samples at the start of the frame", "min": 0, "max": 3800},
        "y": {"label": "Level (dBFS)", "min": -110, "max": 0},
        "series": [
            {"name": "Tone", "x": stray, "y": r(tone, 2), "style": "line"},
            {"name": "Floor, per bin", "x": stray, "y": r(floor, 2), "style": "line"},
        ],
    }


FIGURES = {"overflow": overflow, "word-length": word_length, "misframe": misframe}


def main() -> None:
    for name, make in FIGURES.items():
        data = make()
        (HERE / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{name}.json: {sum(len(s['y']) for s in data['series'])} points")


if __name__ == "__main__":
    main()
