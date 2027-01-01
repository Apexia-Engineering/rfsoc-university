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
    return {"tproc": cfg["tprocs"][0]["f_time"], "gen": cfg["gens"][0]["f_fabric"], "ro": cfg["readouts"][0]["f_output"]}


def ticks(us: float, mhz: float) -> int:
    """Whole clock cycles in `us` microseconds: the nearest whole number, as QICK's us2cycles() gives."""
    return int(round(us * mhz))


def envelope_us(gen: dict) -> float:
    """The longest shaped pulse the envelope memory can hold. One memory word per DAC sample."""
    return gen["maxlen"] / gen["fs"]


def trace_us(ro: dict) -> float:
    """The longest trace the decimated buffer can hold."""
    return ro["buf_maxlen"] / ro["f_output"]


def step_hz(unit: dict) -> float:
    """The frequency step of a generator's or a readout's own 32-bit oscillator."""
    return unit["f_dds"] * 1e6 / 2 ** unit["b_dds"]


def common_step_hz(gen: dict, ro: dict) -> float:
    """The smallest step that both oscillators can take: the least common multiple of their two steps."""
    a, b = (Fraction(str(u["f_dds"])) / 2 ** u["b_dds"] for u in (gen, ro))
    whole = lcm(a.denominator, b.denominator)
    return float(Fraction(lcm(int(a * whole), int(b * whole)), whole)) * 1e6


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
