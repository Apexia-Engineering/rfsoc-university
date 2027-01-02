#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""E1 module 4: run the programs of this folder on a simulated cable and say what came back.

    python3 play.py                  the three programs, and where each pulse starts and stops
    python3 play.py --asm            also print the compiled Loopback program
    python3 play.py --loss -12       a 12 dB amplifier in the loop, where an attenuator should be
    python3 play.py --solution       use solution/programs.py
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if "--solution" in sys.argv:
    sys.path.insert(0, str(Path(__file__).resolve().parent / "solution"))
from programs import GainSweep, Loopback, Pair  # noqa: E402
from simboard.chip import Cable  # noqa: E402
from simboard.qicksim import SimSoc  # noqa: E402

CFG = {"freq": 500.0, "gain": 0.5, "length": 0.3, "gap": 0.2, "trig": 0.3, "window": 1.0, "sigma": 0.05, "top": 1.0,
       "steps": 11}


def edges(t: np.ndarray, size: np.ndarray) -> list[float]:
    """Times at which the magnitude crosses half of its maximum."""
    above = size > size.max() / 2
    return [float(t[i + 1]) for i in np.nonzero(above[1:] != above[:-1])[0]]


def trace(soc: SimSoc, program: type, cfg: dict, rounds: int = 20) -> tuple[np.ndarray, np.ndarray]:
    """(time in us since the start of the shot, |I + jQ|)"""
    prog = program(soc, reps=1, final_delay=2.0, cfg=cfg)
    iq = prog.acquire_decimated(soc, rounds=rounds, progress=False)[0]
    return prog.get_time_axis(0) + cfg["trig"], np.abs(iq @ [1, 1j])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--asm", action="store_true")
    ap.add_argument("--loss", type=float, default=6.0, help="dB between DAC and ADC; negative for an amplifier")
    ap.add_argument("--solution", action="store_true", help="run the reference answer")
    args = ap.parse_args()
    soc = SimSoc(Cable(loss_db=args.loss))
    if args.asm:
        print(Loopback(soc, reps=10, final_delay=2.0, cfg=CFG))
    for program in (Loopback, Pair):
        t, size = trace(soc, program, CFG)
        print(f"{program.__name__}: edges at " + ", ".join(f"{e:.3f}" for e in edges(t, size)) +
              f" us, height {np.median(size[size > size.max() / 2]):.0f}")
    prog = GainSweep(soc, reps=100, final_delay=2.0, cfg=CFG)
    mean = np.abs(prog.acquire(soc, progress=False)[0][0] @ [1, 1j])
    if np.ndim(mean) == 0:
        print("GainSweep: one point only, so there is no loop in it yet")
        return
    gains = prog.get_pulse_param("shaped", "gain", as_array=True)
    print("GainSweep:\n   gain   mean of the window")
    for g, m in zip(gains, mean, strict=True):
        print(f"  {g:5.3f}   {m:7.1f}")


if __name__ == "__main__":
    main()
