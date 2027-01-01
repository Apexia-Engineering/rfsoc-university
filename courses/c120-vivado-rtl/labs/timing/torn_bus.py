#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A register that is written on one clock and read on another, with nothing in between. 120 module 13.

    python3 torn_bus.py                        0x000FFF becomes 0x001000, 100,000 times
    python3 torn_bus.py --old 7 --new 8 --spread 0.3

The two clocks are not related, so the reading edge falls anywhere in its period. The bits of the
word travel over different wires and arrive within `--spread` ns of each other. An edge that falls
into that window catches some new bits and some old ones: a number nobody ever wrote.
"""
from __future__ import annotations

import argparse
from collections import Counter

import numpy as np


def torn(old: int, new: int, spread: float, period: float, writes: int = 100_000, bits: int = 24,
         seed: int = 1) -> Counter:
    """What the first reading edge after each write sees."""
    rng = np.random.default_rng(seed)
    arrive = rng.uniform(0, spread, bits)           # fixed when the design is routed
    edge = rng.uniform(0, period, writes)           # new with every write
    seen = np.zeros(writes, dtype=np.int64)
    for b in range(bits):
        value = np.where(edge > arrive[b], new >> b & 1, old >> b & 1)
        seen |= value.astype(np.int64) << b
    return Counter(seen.tolist())


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--old", type=lambda s: int(s, 0), default=0xFFF)
    ap.add_argument("--new", type=lambda s: int(s, 0), default=0x1000)
    ap.add_argument("--spread", type=float, default=0.6, help="ns between the first bit and the last")
    ap.add_argument("--clock", type=float, default=307.2, help="reading clock, MHz")
    a = ap.parse_args(argv)
    seen = torn(a.old, a.new, a.spread, 1000 / a.clock)
    total = sum(seen.values())
    good = seen[a.old] + seen[a.new]
    print(f"0x{a.old:06X} becomes 0x{a.new:06X}: {100 * (total - good) / total:.1f} % of reads are neither")
    for value, n in [v for v in seen.most_common(6) if v[0] not in (a.old, a.new)][:4]:
        print(f"  0x{value:06X}  {100 * n / total:5.2f} %")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
