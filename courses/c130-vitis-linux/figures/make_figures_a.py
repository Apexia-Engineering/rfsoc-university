# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Figures for 130 modules 1 to 6. Run from anywhere: python3 figures/make_figures_a.py

Every curve comes from a function or a program that a lab tests, so a figure and its lab cannot disagree.
Nothing here is random.
"""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LABS = HERE.parent / "labs"
sys.path[:0] = [str(LABS / d) for d in ("hello", "irq-ticker", "dma-coherency")]

import hide  # noqa: E402
import irq_model  # noqa: E402
import uart_clock  # noqa: E402


def save(name: str, fig: dict) -> None:
    (HERE / f"{name}.json").write_text(json.dumps(fig, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(name, sum(len(s["y"]) for s in fig.get("series", [])), "points")


def uart_samples() -> None:
    """The letter H on the wire, 1.5 times too fast, and where the terminal looks at it."""
    data, ratio, bit_us = b"Hello", 1.5, 1e6 / 115200 / 1.5
    n = 21                                                   # two characters and a little
    edges = [k / 10 for k in range(-10, 10 * n + 1)]
    looks = [0.5 * ratio] + [(i + 1.5) * ratio for i in range(8)] + [9.5 * ratio]
    first = uart_clock.receive(data, ratio)[0]
    save("m02-uart-samples", {
        "settings": "UART 8N1 · TOLD 100 MHZ, REALLY 150 MHZ · SENT AT 172,811 BAUD",
        "x": {"label": "Time, µs", "min": -5, "max": round(n * bit_us, 1)},
        "y": {"label": "Level", "min": -0.3, "max": 1.5, "ticks": [0, 1]},
        "series": [{"name": "the line: H, then e", "x": [round(t * bit_us, 3) for t in edges],
                    "y": [uart_clock.line_level(data, t) for t in edges], "style": "step"}],
        "marks": [{"x": round(t * bit_us, 2), "y": uart_clock.line_level(data, t), "label": "start" if k == 0 else "stop" if k == 9 else str(k - 1)}
                  for k, t in enumerate(looks)],
    })
    bits = [uart_clock.line_level(data, t) for t in looks]
    print("  the terminal reads", bits, "=", hex(first), repr(chr(first)))


def hidden() -> None:
    """How a stale buffer heals itself."""
    kb = list(range(0, 1600, 32))
    save("m04-hidden", {
        "settings": "SIMULATED · 1 MB, 16-WAY CACHE, LEAST RECENTLY USED · 64 KB BUFFER",
        "x": {"label": "Other memory touched in between, KB", "min": 0, "max": 1568},
        "y": {"label": "Still the old data, %", "min": 0, "max": 105},
        "series": [{"x": kb, "y": [round(100 * hide.stale_share(64 * 1024, k * 1024), 1) for k in kb]}],
    })


def clocks() -> None:
    """What a program believes after t real seconds. The two short ones are AMD's usleep, computed as it does."""
    a53, r5 = 33333328, 499999908 // 64
    per_us_a53, per_us_r5 = a53 // 1_000_000, r5 // 1_000_000
    t = [0, 60]
    rate = {
        "usleep(1000000) in a loop, R5F": r5 / (per_us_r5 * 1e6),
        "usleep(1000000) in a loop, A53": a53 / (per_us_a53 * 1e6),
        "sleep(1) in a loop": 1.0,
        "the counter, taken for 100 MHz": a53 / 100e6,
    }
    for name, r in rate.items():
        print(f"   {name}: {r:.4f} s per real second, one second lasts {1 / r:.4f} s")
    save("m05-clocks", {
        "settings": "COMPUTED · COUNTER 33.333328 MHZ (A53), 7.812498 MHZ (R5F)",
        "x": {"label": "Your watch, s", "min": 0, "max": 60},
        "y": {"label": "What the program believes, s", "min": 0, "max": 70},
        "series": [{"name": n, "x": t, "y": [0, round(60 * r, 2)], "dash": n.startswith("sleep")} for n, r in rate.items()],
    })


def load() -> None:
    """What the main program keeps, against the interrupt rate."""
    rates = [10 ** (2 + k / 20) for k in range(0, 81)]
    save("m05-load", {
        "settings": "SIMULATED · ONE PERIODIC INTERRUPT · COST PER INTERRUPT AS LABELLED",
        "x": {"label": "Interrupts asked for, per second", "min": 100, "max": 1e6, "log": True},
        "y": {"label": "Left for the main program, %", "min": 0, "max": 105},
        "series": [{"name": f"{c:g} µs each", "x": [round(f, 1) for f in rates],
                    "y": [round(100 * irq_model.simulate(f, c * 1e-6, 0.5 if f < 2000 else 0.05)[1], 2) for f in rates]} for c in (1, 2, 5)],
    })


def nco() -> None:
    """How far the mixer is from what was asked, with a double and with a float in the program."""
    fs, step = 4915.2, 4915.2 / 2**48
    f = [1234 + k / 97 for k in range(0, 98)]
    def word(mhz: float) -> float:
        return int(mhz * 2**48 / fs) * step
    as_float = lambda v: struct.unpack("f", struct.pack("f", v))[0]  # noqa: E731
    a = [max(abs(word(v) - v) * 1e6, 1e-7) for v in f]
    b = [max(abs(word(as_float(v)) - v) * 1e6, 1e-7) for v in f]
    print(f"   one step {step * 1e12:.2f} uHz, double at worst {max(a):.2e} Hz, float at worst {max(b):.1f} Hz")
    save("m06-nco-error", {
        "settings": "COMPUTED · FS 4,915.2 MSPS · 48-BIT NCO · 98 FREQUENCIES",
        "x": {"label": "Asked for, MHz", "min": 1234, "max": 1235},
        "y": {"label": "Error, Hz", "min": 1e-7, "max": 1e3, "log": True},
        "series": [{"name": "the program keeps it in a float", "x": [round(v, 4) for v in f], "y": [float(f"{v:.3g}") for v in b], "style": "points"},
                   {"name": "in a double", "x": [round(v, 4) for v in f], "y": [float(f"{v:.3g}") for v in a], "style": "points"}],
        "lines": [{"y": float(f"{step * 1e6:.3g}"), "label": "one step of the NCO, 17.5 µHz"}],
    })


if __name__ == "__main__":
    uart_samples()
    hidden()
    clocks()
    load()
    nco()
