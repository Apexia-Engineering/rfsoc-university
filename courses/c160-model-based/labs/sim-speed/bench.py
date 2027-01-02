#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Time one 16-tap filter four ways and say how far each is from real time.

    python3 bench.py                 about half a minute
    python3 bench.py --rate 307.2    compare with another sample rate, in MSPS

All four return the same checksum, so all four did the same work. The time is processor time,
which on a quiet machine is the time you wait, and on a busy one is less.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parent
SMOKE = LAB.parents[2] / "s6-matlab-setup/labs/fir-smoke"
sys.path.insert(0, str(SMOKE))
import fir_model  # noqa: E402

BUILD = LAB / "build"


def stimulus(n: int) -> np.ndarray:
    """0, 12345, 24690, ... wrapped to 16 bits: what both testbenches feed the filter."""
    return ((np.arange(n, dtype=np.int64) * 12345 + 32768) % 65536) - 32768


def checksum(y) -> int:
    total = int(np.sum(np.asarray(y, dtype=np.int64))) & 0xFFFFFFFF
    return total - (1 << 32) if total >> 31 else total


def numpy_way(n: int) -> int:
    return checksum(fir_model.fir(stimulus(n)))


def loop_way(n: int) -> int:
    """One sample at a time, in plain Python: the shape of a sample-based model."""
    h = [int(v) for v in fir_model.H]
    taps, total = [0] * len(h), 0
    for x in stimulus(n).tolist():
        taps = [x] + taps[:-1]
        acc = sum(a * b for a, b in zip(h, taps))
        y, rest = acc >> 15, acc & 0x7FFF
        if rest > 0x4000 or (rest == 0x4000 and y & 1):
            y += 1
        total += max(-32768, min(32767, y))
    return checksum([total])


def build() -> None:
    BUILD.mkdir(exist_ok=True)
    quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    subprocess.run(["verilator", "--cc", "--exe", "--build", "-O3", "-Wno-fatal", "--top-module", "fir_core",
                    SMOKE / "rtl/fir_core.v", LAB / "speed.cpp", "-Mdir", "obj"], cwd=BUILD, check=True, **quiet)


def icarus_way(n: int) -> int:
    vvp = BUILD / f"speed_{n}.vvp"
    subprocess.run(["iverilog", "-g2012", f"-Ptb_speed.SAMPLES={n}", "-o", vvp, LAB / "tb_speed.v",
                    SMOKE / "rtl/fir_core.v"], check=True)
    return int(subprocess.run(["vvp", "-n", vvp], check=True, text=True, capture_output=True).stdout)


def verilator_way(n: int) -> int:
    return int(subprocess.run([BUILD / "obj/Vfir_core", str(n)], check=True, text=True, capture_output=True).stdout)


WAYS = {"NumPy, whole array at once": (numpy_way, 20_000_000), "Python, sample by sample": (loop_way, 50_000),
        "Icarus, event by event": (icarus_way, 50_000), "Verilator, compiled": (verilator_way, 20_000_000)}


def cpu() -> float:
    """Seconds of processor time so far, this process and the programs it has run."""
    return sum(os.times()[:4])


def speed(name: str, scale: float = 1.0) -> float:
    """Samples per second of processor time."""
    fn, n = WAYS[name]
    n = max(200, int(n * scale))
    t0 = cpu()
    fn(n)
    return n / max(cpu() - t0, 0.01)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rate", type=float, default=307.2, help="the real-time rate to compare with, MSPS")
    a = ap.parse_args(argv)
    build()
    print(f"{'':<28}{'samples a second':>17}{'of real time':>14}{'one second takes':>18}")
    for name in WAYS:
        rate = speed(name)
        slow = a.rate * 1e6 / rate
        took = f"{slow:.0f} s" if slow < 120 else f"{slow / 60:.0f} min" if slow < 7200 else f"{slow / 3600:.1f} h"
        print(f"{name:<28}{rate:>17,.0f}{'1/' + format(slow, ',.0f'):>14}{took:>18}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
