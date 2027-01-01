#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""How deep must the FIFO in front of the memory be? Simulate one, beat by beat.

    python3 fifo.py                              one 16-bit ADC stream into the 4x2's DDR4
    python3 fifo.py --in-gbps 130                closer to the limit
    python3 fifo.py --stall-ns 5000              something else holds the memory for 5 us, once

The samples arrive at a steady rate. The memory takes them at its raw rate, except while it
refreshes (tRFC of every tREFI) and for a short turn-around every microsecond, when the
controller reads once to keep its timing (PG150). Simulated: a model of the big effects, not of a
real controller. 230 module 4.
"""
from __future__ import annotations

import argparse

import numpy as np

T_REFI, T_RFC = 7800.0, 350.0             # ns, JEDEC JESD79-4 for 8 Gb parts
T_READ, READ_EVERY = 60.0, 1000.0         # ns lost to one read and two turn-arounds: an estimate


def fill_levels(in_gbps: float, raw_gbps: float, us: float = 40.0, stall_ns: float = 0.0, step: float = 2.0) -> tuple[np.ndarray, np.ndarray]:
    """Bytes waiting in an endless FIFO against time in ns."""
    t = np.arange(0, us * 1000, step)
    busy = ((t % T_REFI) < T_RFC) | (((t + 500) % READ_EVERY) < T_READ)
    if stall_ns:
        busy |= (t >= 10_000) & (t < 10_000 + stall_ns)
    level, out = 0.0, np.empty(len(t))
    gain, drain = in_gbps * step / 8, raw_gbps * step / 8
    for k, b in enumerate(busy):
        level = max(level + gain - (0.0 if b else drain), 0.0)
        out[k] = level
    return t, out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--in-gbps", type=float, default=78.6432)
    ap.add_argument("--raw-gbps", type=float, default=153.6)
    ap.add_argument("--stall-ns", type=float, default=0.0)
    a = ap.parse_args()
    t, level = fill_levels(a.in_gbps, a.raw_gbps, stall_ns=a.stall_ns)
    lost = T_RFC / T_REFI + T_READ / READ_EVERY
    print(f"{a.in_gbps:.1f} Gb/s in, {a.raw_gbps:.1f} Gb/s raw, {1 - lost:.1%} of it usable in this model")
    print(f"fullest: {level.max():.0f} bytes = {int(np.ceil(level.max() / 64))} beats of 512 bits")
    half = level[len(level) // 2:].max()
    if level[-len(level) // 10:].min() > 0 and half > 1.2 * level[: len(level) // 2].max():
        print("it is still growing: no FIFO is deep enough, because the average does not fit")
    elif a.stall_ns:
        after = t[(t > 10_000 + a.stall_ns) & (level < 64)]
        print(f"caught up {after[0] / 1000 - 10 - a.stall_ns / 1000:.1f} us after the stall ended")


if __name__ == "__main__":
    main()
