# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Figures for 120 modules 11 to 16. Run from anywhere: python3 figures/make_figures_c.py

Every signal comes from the functions the labs test, with fixed seeds. All of it is simulated.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LABS = HERE.parent / "labs"
for lab in ("capture", "dac-player", "health"):
    sys.path.insert(0, str(LABS / lab))

import fifo_size  # noqa: E402
import gapcheck  # noqa: E402
import health  # noqa: E402
import wavegen  # noqa: E402

FS, NCO = 307.2, 1228.8


def save(name: str, fig: dict) -> None:
    (HERE / f"{name}.json").write_text(json.dumps(fig, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(name, sum(len(s["y"]) for s in fig.get("series", [])), "points")


def r(v, n: int = 4) -> list[float]:
    return [float(f"{x:.{n}g}") for x in v]


def thin(f: np.ndarray, db: np.ndarray, points: int = 1024) -> tuple[list, list]:
    """Keep the largest bin of every group, so that a line never disappears."""
    g = max(1, len(db) // points)
    n = len(db) // g * g
    k = np.argmax(db[:n].reshape(-1, g), axis=1) + np.arange(0, n, g)
    return [float(f"{v:.7g}") for v in f[k]], [round(float(v), 1) for v in db[k]]


def gap() -> None:
    """One loss of 20 samples, seen three ways."""
    whole = gapcheck.demo_tone(5000)
    cut = gapcheck.drop(whole, 2000, 20)[:4096]
    t = np.arange(1980, 2021)
    save("m11-gap-time", {
        "settings": "SIMULATED · TONE 71.2 MHz FROM THE NCO · 307.2 MSPS · I ONLY",
        "x": {"label": "Sample", "min": 1980, "max": 2020},
        "y": {"label": "I, full scale = 1", "min": -0.3, "max": 0.3},
        "series": [{"name": "samples", "x": t.tolist(), "y": r(cut.real[t]), "style": "line"}],
        "bands": [{"x0": 1999, "x1": 2000, "label": "20 samples are missing here"}],
    })
    f, a = wavegen.spectrum(whole[:4096])
    _, b = wavegen.spectrum(cut)
    save("m11-gap-spectrum", {
        "settings": "SIMULATED · CF 1228.8 MHz · SPAN 307.2 MHz · N 4096 · BLACKMAN-HARRIS",
        "x": {"label": "RF frequency, MHz", "min": 1076, "max": 1382},
        "y": {"label": "dBFS per bin", "min": -130, "max": 0},
        "series": [{"name": "20 samples missing", "x": thin(f, b)[0], "y": thin(f, b)[1]},
                   {"name": "nothing missing", "x": thin(f, a)[0], "y": thin(f, a)[1], "dash": True}],
    })
    n = np.arange(4096)
    still = cut * np.exp(-2j * np.pi * 71.2 / FS * n)
    deg = np.degrees(np.unwrap(np.angle(still)))
    deg -= np.median(deg[:1500])
    k = np.arange(0, 4096, 8)
    save("m11-gap-phase", {
        "settings": "SIMULATED · PHASE LEFT AFTER THE TONE'S OWN TURNING IS TAKEN OUT",
        "x": {"label": "Sample", "min": 0, "max": 4096, "ticks": [0, 1000, 2000, 3000, 4000]},
        "y": {"label": "Phase, degrees", "min": -180, "max": 60},
        "series": [{"name": "capture", "x": k.tolist(), "y": r(deg[k])}],
        "marks": [{"x": 2000, "y": float(round(deg[2100])), "label": "-131°"}],
    })


def slow_reader() -> None:
    """Reader at 300 MHz, writer at 307.2 MHz, same width, after the FIFO has filled."""
    x = gapcheck.demo_tone(90000)
    late = gapcheck.slow_reader(x, 307.2, 300, 1024)[50000:50000 + 32768]
    f, db = wavegen.spectrum(late)
    save("m11-slow-reader", {
        "settings": "SIMULATED · CF 1228.8 MHz · SPAN 307.2 MHz · N 32768 · ONE 1300 MHz TONE",
        "x": {"label": "RF frequency, MHz", "min": 1076, "max": 1382},
        "y": {"label": "dBFS per bin", "min": -120, "max": 0},
        "series": [{"name": "capture", "x": thin(f, db)[0], "y": thin(f, db)[1]}],
    })
    top = wavegen.lines(f, db, 4, guard=20)
    print("  lines", [(round(m, 2), round(v, 1)) for m, v in top])


def fill() -> None:
    """FIFO fill over one capture, for three memory sides."""
    t = np.linspace(0, 13.333, 200)
    rate_in = 9830.4
    out = []
    for name, rate in (("one port, 4800 MB/s", 4800), ("two ports, 9600 MB/s", 9600), ("PL DDR4, 17088 MB/s", 17088)):
        out.append({"name": name, "x": r(t), "y": r(np.maximum(0, (rate_in - rate) * t / 1000))})
    save("m11-fifo-fill", {
        "settings": "ONE ADC · I/Q · DECIMATE BY 2 · 9830.4 MB/s IN",
        "x": {"label": "Time since the trigger, µs", "min": 0, "max": 13.5},
        "y": {"label": "Waiting in the FIFO, kB", "min": 0, "max": 80},
        "series": out,
        "lines": [{"y": 65.536, "label": "4096 beats of 16 bytes"}],
    })


def click() -> None:
    """A 1024-sample loop that does not close, and one that does."""
    a = wavegen.looped(wavegen.tone(237 + 1 / 3, 1024, 0.3535), 1 << 18)
    b = wavegen.looped(wavegen.tone(237, 1024, 0.3535), 1 << 18)
    f, da = wavegen.spectrum(a)
    _, db = wavegen.spectrum(b)
    keep = np.abs(f - 1300) < 6
    series = []
    for name, d in (("237.33 cycles in the loop", da), ("237 cycles in the loop", db)):
        x, y = thin(f[keep], np.maximum(d[keep], -140), 2000)
        series.append({"name": name, "x": x, "y": y, "dash": name.startswith("237 ")})
    save("m12-click", {
        "settings": "SIMULATED · LOOP 1024 SAMPLES, 3.33 µs · RBW 2.3 kHz",
        "x": {"label": "RF frequency, MHz", "min": 1294, "max": 1306},
        "y": {"label": "dBFS", "min": -130, "max": 0},
        "series": series,
    })


def flat_comb() -> None:
    """One bad word in every loop."""
    x = wavegen.tone(237, 1024, 0.3535)
    x[0] = 0
    f, d = wavegen.spectrum(wavegen.looped(x, 1 << 17))
    keep = np.abs(f - 1300) < 6
    xs, ys = thin(f[keep], np.maximum(d[keep], -140), 2000)
    save("m12-flat-comb", {
        "settings": "SIMULATED · CF 1300 MHz · SPAN 12 MHz · RBW 4.7 kHz",
        "x": {"label": "RF frequency, MHz", "min": 1294, "max": 1306},
        "y": {"label": "dBFS", "min": -130, "max": 0},
        "series": [{"name": "DAC output", "x": xs, "y": ys}],
    })


def lane_late() -> None:
    c = health.FAULTS["lane-late"][1](health.good())
    f, d = wavegen.spectrum((c[:, 0] + 1j * c[:, 1]) / 32768)
    xs, ys = thin(f, d)
    save("m16-lane-late", {
        "settings": "SIMULATED · CF 1228.8 MHz · SPAN 307.2 MHz · N 4096",
        "x": {"label": "RF frequency, MHz", "min": 1076, "max": 1382},
        "y": {"label": "dBFS per bin", "min": -130, "max": 0},
        "series": [{"name": "capture", "x": xs, "y": ys}],
    })
    print("  lines", [(round(m, 1), round(v, 1)) for m, v in wavegen.lines(f, d, 5)])


def main() -> None:
    assert fifo_size.HP_PORT == 4800
    for fig in (gap, slow_reader, fill, click, flat_comb, lane_late):
        fig()


if __name__ == "__main__":
    main()
