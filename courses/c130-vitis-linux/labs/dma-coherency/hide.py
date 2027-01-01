#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Why a missing invalidate disappears when you add code.

A program reads a buffer. A DMA then writes new data to the same memory, and nobody tells the cache.
Before the program reads the buffer again it touches some other memory. How much of the buffer is still
the old copy?

The model is a cache of the size and shape of the A53 cluster's L2 in this chip (1 MB, 16 ways, 64-byte
lines, AMD UG1085), replacing the line that was used longest ago. The real chip has an L1 in front of it
and its own way of choosing, so read the shape of the curve, not the exact numbers.
"""
from __future__ import annotations

from collections import OrderedDict

LINE, WAYS, SETS = 64, 16, 1024   # 1 MB


class Cache:
    def __init__(self) -> None:
        self.sets = [OrderedDict() for _ in range(SETS)]

    def read(self, address: int) -> bool:
        """Read one byte. True if the line was already here."""
        line = address // LINE
        ways = self.sets[line % SETS]
        hit = line in ways
        if hit:
            ways.move_to_end(line)
        else:
            if len(ways) == WAYS:
                ways.popitem(last=False)
            ways[line] = True
        return hit


def stale_share(buffer_bytes: int, other_bytes: int) -> float:
    """The part of the buffer that still shows the old data, 0 to 1."""
    cache = Cache()
    for a in range(0, buffer_bytes, LINE):
        cache.read(a)                                   # the program reads block 1
    for a in range(0, other_bytes, LINE):
        cache.read(0x1000_0000 + a)                     # and then something else
    lines = range(0, buffer_bytes, LINE)
    return sum(cache.read(a) for a in lines) / len(lines)   # a hit is a line the DMA's data never reached


if __name__ == "__main__":
    print("a 64 KB buffer, one missing invalidate")
    print("other memory touched   still old")
    for kb in (0, 64, 256, 512, 896, 960, 992, 1024, 2048):
        print(f"{kb:12d} KB {100 * stale_share(64 * 1024, kb * 1024):11.0f} %")
