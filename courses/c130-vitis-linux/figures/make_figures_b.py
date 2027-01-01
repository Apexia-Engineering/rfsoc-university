#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Figures of 130, modules 7 to 13. Computed or simulated from a fixed seed: a rebuild changes nothing.

    python3 figures/make_figures_b.py

Writes the JSON files next to this script and prints the numbers that the lessons quote.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
WIRE = 1538 * 8 / 1e9 * 1e3             # ms for one full frame on gigabit Ethernet, gaps included
SMALL, LARGE = 92, 3640                 # full packets that fit into Linux's default and a 4 MB buffer (measured)


def save(name: str, data: dict) -> None:
    (HERE / f"{name}.json").write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="ascii")


def buffer_fill(pause_from: float = 2.0, pause: float = 5.0, until: float = 12.0) -> None:
    """Packets arrive at line rate. The program reads twice as fast, and sleeps for 5 ms once."""
    series, lost = [], {}
    for name, room in (("default buffer, 92 packets", SMALL), ("4 MB, 3640 packets", LARGE)):
        fill, out, x, y = 0.0, 0, [], []
        t = 0.0
        while t < until:
            awake = not pause_from <= t < pause_from + pause
            if fill + 1 > room:
                out += 1
            else:
                fill += 1
            if awake:
                fill = max(fill - 2, 0)
            x.append(round(t, 3))
            y.append(round(fill))
            t += WIRE
        series.append({"name": name, "x": x[::3], "y": y[::3]})
        lost[name] = out
    save("udp-buffer", {"settings": "1 GbE · 81,274 PACKETS/S · READER ASLEEP 2 TO 7 MS",
                        "x": {"label": "time (ms)"}, "y": {"label": "packets waiting"}, "series": series})
    print("lost while the reader sleeps 5 ms:", lost)
    print(f"the default buffer lasts {SMALL * WIRE:.2f} ms, 4 MB lasts {LARGE * WIRE:.1f} ms")


def loss_maps(n: int = 20_000) -> None:
    """Two streams that lose the same share: one packet at a time, and 90 in a row."""
    rng = random.Random(5)
    single = sorted(rng.sample(range(n), 360))
    starts = sorted(rng.sample(range(0, n - 100, 500), 4))
    burst = [s + k for s in starts for k in range(90)]
    save("loss-maps", {"settings": "20,000 PACKETS · 360 LOST IN BOTH", "x": {"label": "packet number"},
                       "y": {"label": "stream (A is 2, B is 1)", "min": 0, "max": 3},
                       "series": [{"name": "stream A", "x": single, "y": [2] * 360, "style": "points"},
                                  {"name": "stream B", "x": burst, "y": [1] * 360, "style": "points"}]})
    print("loss share", 360 / n, "bursts start at", starts)


def clock_step(seconds: float = 60.0) -> None:
    """A stamp from CLOCK_REALTIME in each packet, less the time that the sample count says."""
    rng = random.Random(3)
    x, y = [], []
    for i in range(600):
        t = seconds * i / 600
        offset = 0.002 * t                                  # the board's clock runs 2 ppm fast: 2 us each second
        if t >= 24:
            offset -= 640                                   # the time service steps it back by 640 ms
        x.append(round(t, 2))
        y.append(round(offset + abs(rng.gauss(0, 0.4)), 3))
    save("clock-step", {"settings": "ONE STAMP EVERY 100 MS · 19.2 MSPS", "x": {"label": "time by sample count (s)"},
                        "y": {"label": "packet stamp minus sample time (ms)"}, "series": [{"name": "stamp", "x": x, "y": y}]})


if __name__ == "__main__":
    buffer_fill()
    loss_maps()
    clock_step()
