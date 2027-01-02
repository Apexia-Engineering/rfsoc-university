#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Make the 220 figures. Everything is simulated, from fixed seeds, so a rebuild changes nothing.

    python3 figures/make_figures.py

Writes the JSON files next to this script and prints the numbers the lessons quote.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for lab in ("clocks", "ref-plan", "two-way", "two-boards"):
    sys.path.insert(0, os.path.join(HERE, "..", "labs", lab))
import clocks as ck  # noqa: E402
import ref_plan as rp  # noqa: E402
import two_boards as tb  # noqa: E402


def save(name, data):
    with open(os.path.join(HERE, name + ".json"), "w") as f:
        json.dump(data, f, separators=(",", ":"))
        f.write("\n")


def r(v, d=3):
    return [round(float(x), d) for x in v]


def phase_shapes():
    """Four phase records of two boards at 1000 MHz over ten minutes, and what the lab's judge says of each."""
    rng = np.random.default_rng(1)
    t = np.arange(0, 600, 3.0)
    warm = 9 * np.sin(2 * np.pi * t / 420 + 0.4) + 4 * np.sin(2 * np.pi * t / 170)
    shapes = {
        "A": 30 + rng.normal(0, 0.5, t.size),
        "B": -70 + 0.25 * t + rng.normal(0, 0.5, t.size),
        "C": -20 + warm + rng.normal(0, 0.5, t.size),
        "D": 75 + rng.normal(0, 0.5, t.size) - 45 * (t > 350),
    }
    series = []
    for name, p in shapes.items():
        print("shape", name, *ck.judge(t, p, 1e9))
        series.append({"name": f"pair {name}", "x0": 0, "dx": 0.05, "y": r(p, 2)})
    save("phase-shapes", {"settings": "TONE 1000 MHz · ONE CAPTURE EVERY 3 s · SIMULATED",
                          "x": {"label": "Time (minutes)", "min": 0, "max": 10},
                          "y": {"label": "Phase, board B minus board A (degrees)", "min": -80, "max": 120}, "series": series})


def power_ups():
    plan = rp.PLANS["mts"]
    boots = rp.two_boards(plan, 24, 1000, seed=11)
    rng = np.random.default_rng(3)
    ph = np.array([p for _, p in boots]) + 112 + rng.normal(0, 0.6, len(boots))
    print("power-ups:", r(ph, 1), "SYSREF", [round(d) for d, _ in boots])
    save("power-ups", {"settings": "TONE 1000 MHz · 24 POWER CYCLES OF BOTH BOARDS · SIMULATED",
                       "x": {"label": "Power cycle", "min": 0, "max": 25},
                       "y": {"label": "Phase, board B minus board A (degrees)", "min": 40, "max": 180},
                       "series": [{"name": "after each power cycle", "x": list(range(1, 25)), "y": r(ph, 1), "style": "points"}]})


def gpsdo():
    rng = np.random.default_rng(220)
    n = 12 * 3600
    free, gps = ck.oscillator(ck.OCXO, n, 1.0, rng), ck.gps_pps(n, 1.0, rng)
    lock = ck.discipline(free, gps, 1.0, 1000.0)
    taus = ck.octaves(n)
    series = [{"name": name, "x": taus, "y": [float(f"{ck.adev(x, 1, m):.3g}") for m in taus]}
              for name, x in (("oven oscillator alone", free), ("GPS receiver's PPS", gps), ("the two together (GPSDO)", lock))]
    save("allan", {"settings": "1 s SAMPLES · 12 HOURS · LOOP TIME CONSTANT 1000 s · SIMULATED",
                   "x": {"label": "Averaging time (s)", "min": 1, "max": 10000, "log": True},
                   "y": {"label": "Allan deviation", "min": 1e-12, "max": 1e-7, "log": True}, "series": series})
    # Two GPSDOs side by side: the time between their outputs.
    rng = np.random.default_rng(5)
    xs = []
    for _ in range(2):
        o = ck.Osc(ck.OCXO.white_fm, ck.OCXO.random_walk, rng.normal(0, 1e-9))
        xs.append(ck.discipline(ck.oscillator(o, n, 1.0, rng), ck.gps_pps(n, 1.0, rng), 1.0, 1000.0))
    d = (xs[1] - xs[0])[6 * 3600:]
    print(f"two GPSDOs, six hours: {np.std(d) * 1e9:.1f} ns RMS apart, {np.ptp(d) * 1e9:.0f} ns peak to peak, "
          f"{np.ptp(d) * 1e9:.0f} cycles at 1 GHz")
    k = 30
    save("two-gpsdos", {"settings": "TWO GPSDOS · SAME ROOM, SEPARATE RECEIVERS · SIMULATED",
                        "x": {"label": "Time (hours)", "min": 0, "max": 6},
                        "y": {"label": "Difference between their outputs (ns)"},
                        "series": [{"x0": 0, "dx": k / 3600, "y": r(d[::k] * 1e9, 2)}]})


def correlation():
    """The same slip seen by a tone and by a wideband signal."""
    rng = np.random.default_rng(2)
    series = []
    for name, late in (("before", 0.22e-9), ("after", 100.22e-9)):
        a, b, _ = tb.captures(tb.Pair(np.array([late]), np.zeros(1)), 0, rng)
        n = tb.N
        c = np.fft.ifft(np.fft.fft(b, 2 * n) * np.conj(np.fft.fft(a, 2 * n)))
        c = np.abs(c) / np.sqrt(np.sum(np.abs(a) ** 2) * np.sum(np.abs(b) ** 2))
        lag = np.arange(-20, 60)
        series.append({"name": name, "x": r(lag / tb.FS * 1e9, 2), "y": r(c[lag], 4)})
        print("correlation", name, "peak at", lag[np.argmax(c[lag])] / tb.FS * 1e9, "ns")
    save("slip-correlation", {"settings": "4096 SAMPLES · 307.2 MSPS · SNR 0 dB PER BOARD · SIMULATED",
                              "x": {"label": "Delay of board B against board A (ns)", "min": -60, "max": 190},
                              "y": {"label": "Correlation", "min": 0, "max": 0.6}, "series": series})


def array_gain():
    ph = np.linspace(-180, 180, 181)
    # Two equal boards: the signal adds with the phase error, the noise always adds in power.
    gain = 10 * np.log10(np.maximum((1 + np.cos(np.radians(ph))), 1e-3))
    save("array-gain", {"settings": "TWO EQUAL BOARDS · INDEPENDENT NOISE",
                        "x": {"label": "Phase error between the boards (degrees)", "min": -180, "max": 180, "ticks": [-180, -120, -60, 0, 60, 120, 180]},
                        "y": {"label": "SNR against one board alone (dB)", "min": -20, "max": 5},
                        "series": [{"x": r(ph, 0), "y": r(gain, 2)}], "lines": [{"y": 0, "label": "one board alone"}]})
    for p in (10, 20, 45, 90):
        print(f"phase error {p} deg: gain {10 * np.log10(1 + np.cos(np.radians(p))):.2f} dB")


if __name__ == "__main__":
    phase_shapes()
    power_ups()
    gpsdo()
    correlation()
    array_gain()
