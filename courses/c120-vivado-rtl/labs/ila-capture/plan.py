#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What an ILA costs, and how long a stretch of time it shows.

    python3 plan.py                              a small table
    python3 plan.py --bits 130 --depth 4096 --mhz 307.2
"""
from __future__ import annotations

import argparse
from math import ceil

DEPTHS = (1024, 2048, 4096, 8192, 16384, 32768, 65536, 131072)  # what UG908 offers
SHAPES = ((512, 72), (1024, 36), (2048, 18), (4096, 9), (8192, 4), (16384, 2), (32768, 1))  # one RAMB36
BLOCKS = 1080  # in an XCZU48DR


def brams(bits: int, depth: int) -> int:
    """Block RAMs to store `bits` probe bits `depth` deep. The ILA adds a few bits of its own."""
    return min(ceil(depth / d) * ceil(bits / w) for d, w in SHAPES)


def window_us(depth: int, mhz: float) -> float:
    return depth / mhz


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bits", type=int)
    ap.add_argument("--depth", type=int, default=1024, choices=DEPTHS)
    ap.add_argument("--mhz", type=float, default=100.0)
    a = ap.parse_args()
    rows = [(a.bits, a.depth, a.mhz)] if a.bits else [
        (54, 1024, 100.0), (54, 4096, 100.0), (54, 65536, 100.0), (256, 1024, 307.2), (256, 16384, 307.2), (256, 131072, 307.2)]
    print(" bits    depth      MHz   window      block RAM   of an XCZU48DR")
    for bits, depth, mhz in rows:
        n = brams(bits, depth)
        print(f"{bits:5}  {depth:7}  {mhz:7.1f}  {window_us(depth, mhz):7.2f} us  {n:6}      {n / BLOCKS:7.1%}"
              + ("   does not fit" if n > BLOCKS else ""))
