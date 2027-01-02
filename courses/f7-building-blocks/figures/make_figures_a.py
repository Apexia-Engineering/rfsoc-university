# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Figures for F7 modules 1 to 7. Run from anywhere: python3 figures/make_figures_a.py

Every curve comes from the same functions the labs test, so a figure and its lab cannot disagree.
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LABS = HERE.parent / "labs"
for lab in ("device-budget", "adders", "block-ram", "delay-line", "mac", "fifo"):
    sys.path.insert(0, str(LABS / lab))

import bram_count  # noqa: E402
import budget  # noqa: E402
import carry  # noqa: E402
import dsp_count  # noqa: E402
import fifo_depth  # noqa: E402
import lut_cost  # noqa: E402


def save(name: str, fig: dict) -> None:
    (HERE / f"{name}.json").write_text(json.dumps(fig, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(name, sum(len(s["y"]) for s in fig.get("series", [])), "points")


def r(x: float, n: int = 4) -> float:
    return float(f"{x:.{n}g}")


def onchip_memory() -> None:
    """How long the on-chip memory lasts against the total sample rate."""
    gsps = [r(0.1 * 10 ** (i / 40)) for i in range(0, 105)]
    us = [budget.rates(g * 1e3, 300) for g in gsps]
    save("onchip-memory", {
        "settings": "XCZU48DR · 16-BIT SAMPLES · EVERY BLOCK USED",
        "x": {"label": "Total sample rate, GSPS", "log": True, "min": 0.1, "max": 40, "ticks": [0.1, 0.5, 1, 5, 10, 40]},
        "y": {"label": "Time it can hold, µs", "log": True, "min": 10, "max": 50000, "ticks": [10, 100, 1000, 10000]},
        "series": [
            {"name": "block RAM and UltraRAM", "x": gsps, "y": [r(u["bram_us"] + u["uram_us"]) for u in us]},
            {"name": "UltraRAM alone", "x": gsps, "y": [r(u["uram_us"]) for u in us], "dash": True},
        ],
        "marks": [{"x": 4.9152, "y": r(506.25 + 300), "label": "one RF-ADC"}, {"x": 19.66, "y": r((506.25 + 300) / 4), "label": "four"}],
    })


def carry_length() -> None:
    """Fmax of a registered adder against its width, beside plain logic."""
    widths = list(range(8, 385, 8))
    one = [r(carry.fmax(carry.adder_path(w))) for w in widths]
    save("carry-length", {
        "settings": "-2 SPEED GRADE · 0.3 NS ASSUMED PER WIRE · 0.1 NS FOR UNCERTAINTY AND SKEW",
        "x": {"label": "Adder width, bits", "min": 0, "max": 384},
        "y": {"label": "Estimated limit, MHz", "min": 200, "max": 1300},
        "series": [
            {"name": "one registered adder", "x": widths, "y": one},
            {"name": "the same on a -1 part", "x": widths, "y": [r(carry.fmax(carry.adder_path(w, 1))) for w in widths], "dash": True},
        ],
        "lines": [{"y": 775, "label": "clock buffers stop here, 775 MHz"}, {"y": 307.2, "label": "a 307.2 MHz fabric clock"}],
        "marks": [{"x": 48, "y": r(carry.fmax(carry.adder_path(48))), "label": "48 bits"}],
    })


def bram_staircase() -> None:
    """36 Kb blocks against depth, at three widths one step apart."""
    depths = sorted({*range(256, 8193, 64), *(d + 1 for d in (512, 1024, 2048, 4096))})
    save("bram-staircase", {
        "settings": "SIMPLE DUAL PORT · COUNTED BY HAND",
        "x": {"label": "Words", "min": 0, "max": 8192, "ticks": [0, 1024, 2048, 4096, 6144, 8192]},
        "y": {"label": "36 Kb blocks", "min": 0, "max": 10},
        "series": [{"name": f"{w} bits wide", "x": depths, "y": [bram_count.bram(d, w)[0] for d in depths], "style": "step", "dash": w == 32}
                   for w in (37, 36, 18)],
    })


def delay_cost() -> None:
    """LUTs and flip-flops for a 32-bit delay, by length."""
    n = list(range(2, 201))
    save("delay-cost", {
        "settings": "32 BITS WIDE · BY HAND, UG574 RULES",
        "x": {"label": "Delay, clocks", "min": 0, "max": 200},
        "y": {"label": "LUTs or flip-flops", "log": True, "min": 10, "max": 10000, "ticks": [10, 100, 1000, 10000]},
        "series": [
            {"name": "flip-flops, data reset", "x": n, "y": [32 * d for d in n], "dash": True},
            {"name": "LUTs, as shift registers", "x": n, "y": [lut_cost.srl_luts(32, d) for d in n], "style": "step"},
        ],
    })


def dsp_width() -> None:
    """DSP48E2 slices for a square signed multiplier."""
    w = list(range(8, 54))
    save("dsp-width", {
        "settings": "SIGNED W X W MULTIPLIER · COUNTED BY HAND",
        "x": {"label": "Operand width W, bits", "min": 8, "max": 53},
        "y": {"label": "DSP48E2 slices", "min": 0, "max": 10},
        "series": [{"name": "slices", "x": w, "y": [dsp_count.dsps(x, x) for x in w], "style": "step"}],
        "marks": [{"x": 18, "y": 1, "label": "18 bits: 1"}, {"x": 27, "y": 2, "label": "27 bits: 2"}, {"x": 35, "y": 4, "label": "35 bits: 4"}],
    })


def fifo_overnight() -> None:
    """Level of two FIFOs over eight hours: bursts only, and bursts plus a tiny rate difference."""
    rng = random.Random(21)
    minutes = [2 * i for i in range(241)]
    base = [180 + rng.randrange(0, 26) for _ in minutes]  # the highest level seen in each two minutes
    gain = fifo_depth.drift_rate(0.0005, 245.76) * 60      # words a minute
    save("fifo-overnight", {
        "settings": "SIMULATED · DEPTH 4096 · HIGHEST LEVEL IN EACH 2 MINUTES",
        "x": {"label": "Minutes since start", "min": 0, "max": 480, "ticks": [0, 60, 120, 180, 240, 300, 360, 420, 480]},
        "y": {"label": "Words in the FIFO", "min": 0, "max": 4400},
        "series": [
            {"name": "FIFO A", "x": minutes, "y": [b + round(gain * m) for m, b in zip(minutes, base)]},
            {"name": "FIFO B", "x": minutes, "y": [180 + rng.randrange(0, 26) for _ in minutes]},
        ],
        "lines": [{"y": 4096, "label": "full"}],
    })
    print("  FIFO A gains", round(gain, 2), "words a minute")


if __name__ == "__main__":
    for f in (onchip_memory, carry_length, bram_staircase, delay_cost, dsp_width, fifo_overnight):
        f()
