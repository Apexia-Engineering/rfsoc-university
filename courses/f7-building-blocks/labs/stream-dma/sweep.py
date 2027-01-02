#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Measure the DMA's share of a 64-bit bus against its burst length, in simulation.

    make sweep          16 KB per run, with a memory that is always ready

The memory model takes no data in the clock in which an address arrives, so every burst costs one
clock on top of its beats. That makes the expected share L / (L + 1) for bursts of L beats.
"""
from __future__ import annotations

import contextlib
import json
import os
import sys
from pathlib import Path

import f7lab

LAB = Path(__file__).resolve().parent


@contextlib.contextmanager
def silence():
    """Send the simulator's own messages nowhere, so only the table is printed."""
    sys.stdout.flush()
    keep, null = os.dup(1), os.open(os.devnull, os.O_WRONLY)
    keep2 = os.dup(2)
    os.dup2(null, 1)
    os.dup2(null, 2)
    try:
        yield
    finally:
        os.dup2(keep, 1)
        os.dup2(keep2, 2)


def measure(burst: int, hdl: str = "sv") -> dict:
    out = LAB / "build" / f"bench_{hdl}_{burst}.json"
    out.parent.mkdir(exist_ok=True)
    out.unlink(missing_ok=True)
    os.environ["BENCH_OUT"] = str(out)
    os.environ.setdefault("F7_SRC", "solution")
    with silence():
        f7lab.run(LAB, hdl, ["axil_bus", "s2mm_dma"], "s2mm_dma", "bench_burst", parameters={"MAX_BURST": burst})
    return json.loads(out.read_text(encoding="utf-8"))


def main() -> None:
    print("burst  bursts   beats  clocks   share  L/(L+1)   at 300 MHz")
    for burst in (1, 2, 4, 8, 16):
        r = measure(burst)
        share = r["beats"] / r["clocks"]
        print(f"{burst:5}  {r['bursts']:6}  {r['beats']:6}  {r['clocks']:6}  {100 * share:5.1f} %  {100 * burst / (burst + 1):5.1f} %  {share * 300 * 8:6.0f} MB/s")


if __name__ == "__main__":
    main()
