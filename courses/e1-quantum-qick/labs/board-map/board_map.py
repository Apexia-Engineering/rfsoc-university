#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""E1 module 2: what a QICK board description says about time, frequency and memory. No QICK needed.

    python3 board_map.py            both 4x2 firmwares

The two JSON files in ../simboard/boards hold what soc.get_cfg() holds on a board.
"""
from __future__ import annotations

import json
from fractions import Fraction
from math import lcm
from pathlib import Path

BOARDS = next(p for p in Path(__file__).resolve().parents if (p / "simboard").is_dir()) / "simboard" / "boards"


def load(name: str) -> dict:
    return json.loads((BOARDS / f"{name}.json").read_text())


def clocks(cfg: dict) -> dict[str, float]:
    """MHz of the three clocks that a time can be counted in."""
    return {"tproc": 1.0, "gen": 1.0, "ro": 1.0}      # your line here


def ticks(us: float, mhz: float) -> int:
    """Whole clock cycles in `us` microseconds: the nearest whole number, as QICK's us2cycles() gives."""
    return 0      # your line here


def envelope_us(gen: dict) -> float:
    """The longest shaped pulse the envelope memory can hold. One memory word per DAC sample."""
    return 0.0      # your line here


def trace_us(ro: dict) -> float:
    """The longest trace the decimated buffer can hold."""
    return 0.0      # your line here


def step_hz(unit: dict) -> float:
    """The frequency step of a generator's or a readout's own 32-bit oscillator."""
    return 0.0      # your line here


def common_step_hz(gen: dict, ro: dict) -> float:
    """The smallest step that both oscillators can take: the least common multiple of their two steps."""
    return 0.0      # your line here


def main() -> None:
    for name in ("rfsoc4x2_tprocv1", "rfsoc4x2_tprocv2"):
        cfg = load(name)
        gen, ro, c = cfg["gens"][0], cfg["readouts"][0], clocks(cfg)
        print(f"{name}: {cfg['tprocs'][0]['type']}")
        print("  one microsecond:     " + ", ".join(f"{ticks(1, f)} {k} ticks" for k, f in c.items()))
        print(f"  longest envelope:    {envelope_us(gen):.3f} us")
        print(f"  longest trace:       {trace_us(ro):.3f} us")
        print(f"  frequency step:      generator {step_hz(gen):.2f} Hz, readout {step_hz(ro):.2f} Hz, "
              f"both {common_step_hz(gen, ro):.1f} Hz")


if __name__ == "__main__":
    main()
