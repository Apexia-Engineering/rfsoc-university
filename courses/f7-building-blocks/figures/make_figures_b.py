#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Figures for F7 modules 8 to 16. Run it from anywhere, in the course's virtual environment.

    python3 figures/make_figures_b.py

The DMA and memory figures come from real simulations of the labs (Icarus Verilog and cocotb);
the rest is NumPy. Everything is seeded, so the same JSON comes out every time.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LABS = HERE.parent / "labs"
sys.path.insert(0, str(LABS))


def load(lab: str, name: str):
    """Import labs/<lab>/<name>.py under a name of its own: two labs have a sweep.py."""
    spec = importlib.util.spec_from_file_location(f"{lab.replace('-', '_')}_{name}", LABS / lab / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def save(name: str, fig: dict) -> None:
    (HERE / f"{name}.json").write_text(json.dumps(fig) + "\n", encoding="utf-8")
    print(f"wrote {name}.json")


def r(x, n: int = 3) -> list[float]:
    return [round(float(v), n) for v in x]


def burst_length() -> None:
    """Module 10: share of the bus the lab's DMA reaches, against its burst length."""
    import os

    os.environ["F7_SRC"] = "solution"
    sweep = load("stream-dma", "sweep")
    beats = [1, 2, 4, 8, 16]
    got = []
    for b in beats:
        m = sweep.measure(b)
        got.append(100 * m["beats"] / m["clocks"])
    x = np.linspace(1, 16, 61)
    save("dma-burst", {
        "settings": "64 BIT · 16 KB · 1 CLOCK OF OVERHEAD PER BURST",
        "x": {"label": "Beats per burst", "min": 0, "max": 17, "ticks": beats},
        "y": {"label": "Share of the bus (%)", "min": 0, "max": 105},
        "series": [
            {"name": "L / (L + 1)", "x": r(x), "y": r(100 * x / (x + 1)), "dash": True},
            {"name": "simulated DMA", "x": beats, "y": r(got, 2), "style": "points"},
        ],
        "lines": [{"y": 100, "label": "the bus"}],
    })


def reads_in_flight() -> None:
    """Module 11: read bandwidth of the lab's memory against the number of reads in flight."""
    rows = load("axi-memory", "sweep").measure()
    series = []
    for b in (4, 16, 64):
        sel = [q for q in rows if q["beats"] == b]
        series.append({"name": f"{b} beats per burst", "x": [q["in_flight"] for q in sel], "y": r([100 * q["share"] for q in sel], 2)})
    save("reads-in-flight", {
        "settings": "64 BIT · DATA 32 CLOCKS AFTER THE ADDRESS",
        "x": {"label": "Reads in flight", "min": 0.5, "max": 8.5, "ticks": list(range(1, 9))},
        "y": {"label": "Share of the bus (%)", "min": 0, "max": 105},
        "series": series,
    })


def ddr_turnaround() -> None:
    """Module 11: what the DRAM's own rules leave, against how often the bus changes direction."""
    d = load("ddr-and-cache", "ddr_model")
    t = d.Ddr4()
    runs = [1, 2, 4, 8, 16, 32, 64, 128, 256]
    eff = [100 * d.efficiency(d.mixed(20_480, t, n), t) for n in runs]
    save("ddr-turnaround", {
        "settings": "DDR4-2400 · 64 BIT · 64 BYTES PER BURST · MODEL",
        "x": {"label": "Reads in a row before the bus turns to writes", "log": True, "min": 1, "max": 256, "ticks": runs},
        "y": {"label": "Share of the DDR peak (%)", "min": 0, "max": 105},
        "series": [{"name": "model", "x": runs, "y": r(eff, 2)}],
        "lines": [{"y": round(100 * (1 - t.rfc / t.refi), 1), "label": "all that refresh leaves"}],
    })


def stale_capture() -> None:
    """Module 11: a tone captured twice into one buffer, with part of the buffer stale."""
    soc = load("ddr-and-cache", "soc")
    n, buf = 512, 0x4000
    tone = lambda f, ph: np.round(12000 * np.sin(2 * np.pi * f * np.arange(n) + ph)).astype("<i2")  # noqa: E731
    first, second = tone(0.0117, 0.3), tone(0.0117, 2.1)
    ddr = soc.Ddr(1 << 18)
    cpu, dma = soc.Cpu(ddr), soc.Dma(ddr)
    dma.to_memory(buf, first.tobytes())
    cpu.read(buf, 2 * n)
    for line in (0, 1, 2, 4, 5, 6, 7, 9, 10, 13, 14, 15):  # other work pushes these lines out
        cpu.invalidate(buf + 64 * line, 64)
    dma.to_memory(buf, second.tobytes())
    got = np.frombuffer(cpu.read(buf, 2 * n), dtype="<i2")
    wrong = np.flatnonzero(got != second)
    print(f"  stale samples from {wrong[0]} to {wrong[-1]}, {len(wrong)} of {n}")
    save("stale-capture", {
        "settings": "16-BIT SAMPLES · 512 SAMPLES · ONE TONE",
        "x": {"label": "Sample", "min": 0, "max": 511},
        "y": {"label": "Value", "min": -15000, "max": 15000},
        "series": [{"x0": 0, "dx": 1, "y": [int(v) for v in got]}],
    })


def goodput() -> None:
    """Module 14: UDP payload rate on 100 Gb/s Ethernet against the size of the payload."""
    sys.path.insert(0, str(LABS / "ethernet-math" / "solution"))
    import ethernet

    p = np.unique(np.round(np.logspace(np.log10(18), np.log10(8972), 160)).astype(int))
    save("goodput", {
        "settings": "100 Gb/s ETHERNET · UDP OVER IPV4",
        "x": {"label": "UDP payload per packet (bytes)", "log": True, "min": 18, "max": 9000, "ticks": [18, 64, 256, 1472, 8972]},
        "y": {"label": "Payload rate (Gb/s)", "min": 0, "max": 105},
        "series": [{"name": "goodput", "x": [int(v) for v in p], "y": r([ethernet.goodput(int(v)) for v in p], 2)}],
        "marks": [
            {"x": 1472, "y": round(ethernet.goodput(1472), 2), "label": "95.7 at 1472"},
            {"x": 64, "y": round(ethernet.goodput(64), 2), "label": "49.2 at 64"},
        ],
        "lines": [{"y": 100, "label": "line rate"}],
    })


def word_order() -> None:
    """Module 15: the spectrum of a tone when the eight samples of every beat are reversed."""
    n, fs, f = 4096, 2457.6, 300.0
    rng = np.random.default_rng(15)
    x = 0.4 * np.exp(2j * np.pi * f / fs * np.arange(n)) + 2e-4 * (rng.standard_normal(n) + 1j * rng.standard_normal(n))
    bad = x.reshape(-1, 8)[:, ::-1].reshape(-1)
    k = np.arange(n)
    w = 0.35875 - 0.48829 * np.cos(2 * np.pi * k / n) + 0.14128 * np.cos(4 * np.pi * k / n) - 0.01168 * np.cos(6 * np.pi * k / n)
    spec = lambda v: 20 * np.log10(np.abs(np.fft.fftshift(np.fft.fft(v * w))) / w.sum() + 1e-9)  # noqa: E731
    s = spec(bad)
    freq = (k - n / 2) * fs / n
    lines = [round(float(freq[i]), 1) for i in range(4, n - 4) if s[i] > -60 and s[i] == s[i - 4 : i + 5].max()]
    print(f"  lines above -60 dBFS at {lines} MHz, spacing {fs / 8} MHz")
    save("word-order", {
        "settings": "SPAN 2457.6 MHz · N 4096 · BLACKMAN-HARRIS",
        "x": {"label": "Frequency from the NCO (MHz)", "min": -1228.8, "max": 1228.8},
        "y": {"label": "dBFS per bin", "min": -120, "max": 0},
        "series": [{"x0": -1228.8, "dx": fs / n, "y": r(s, 1)}],
    })


if __name__ == "__main__":
    burst_length()
    reads_in_flight()
    ddr_turnaround()
    stale_capture()
    goodput()
    word_order()
