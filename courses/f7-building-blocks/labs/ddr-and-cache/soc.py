# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A processor with a cache, a DMA engine without one, and the DDR they share.

The cache is the kind every application processor has: 64-byte lines, write-back (a write stays in
the cache until the line is pushed out) and write-allocate (a write to a line that is not there
fetches it first). The DMA engine goes straight to DDR, like one on an S_AXI_HP port. Nothing tells
either of them what the other has done. That is what "not coherent" means.
"""
from __future__ import annotations

from collections import OrderedDict

LINE = 64


class Ddr:
    def __init__(self, size: int):
        self.data = bytearray(size)


class Cpu:
    """Reads and writes through a set-associative, write-back cache (32 KB, 4 ways by default)."""

    def __init__(self, ddr: Ddr, size: int = 32 * 1024, ways: int = 4):
        self.ddr, self.ways, self.sets = ddr, ways, size // (ways * LINE)
        # One OrderedDict per set: line address -> [bytes, dirty]. The oldest entry goes first.
        self.cache: list[OrderedDict[int, list]] = [OrderedDict() for _ in range(self.sets)]

    def _line(self, at: int) -> list:
        """The cache line that holds address `at`, fetched from DDR if it is not in the cache."""
        base = at // LINE * LINE
        ways = self.cache[base // LINE % self.sets]
        if base in ways:
            ways.move_to_end(base)
            return ways[base]
        if len(ways) >= self.ways:
            old, (data, dirty) = ways.popitem(last=False)
            if dirty:
                self.ddr.data[old : old + LINE] = data  # write-back, whenever the cache feels like it
        ways[base] = [bytearray(self.ddr.data[base : base + LINE]), False]
        return ways[base]

    def read(self, at: int, n: int) -> bytes:
        out = bytearray()
        for a in range(at, at + n):
            out.append(self._line(a)[0][a % LINE])
        return bytes(out)

    def write(self, at: int, data: bytes) -> None:
        for i, byte in enumerate(data):
            line = self._line(at + i)
            line[0][(at + i) % LINE] = byte
            line[1] = True

    def flush(self, at: int, n: int) -> None:
        """Push every dirty line of this range out to DDR. The CPU keeps its clean copy."""
        for base in range(at // LINE * LINE, at + n, LINE):
            ways = self.cache[base // LINE % self.sets]
            if base in ways and ways[base][1]:
                self.ddr.data[base : base + LINE] = ways[base][0]
                ways[base][1] = False

    def invalidate(self, at: int, n: int) -> None:
        """Throw away the cached copy of this range, so that the next read comes from DDR.

        A dirty line is thrown away too: whatever the CPU had written there is gone.
        """
        for base in range(at // LINE * LINE, at + n, LINE):
            self.cache[base // LINE % self.sets].pop(base, None)


class Dma:
    """Moves bytes between a stream and DDR, and never looks at the cache."""

    def __init__(self, ddr: Ddr):
        self.ddr = ddr

    def to_memory(self, at: int, data: bytes) -> None:
        self.ddr.data[at : at + len(data)] = data

    def from_memory(self, at: int, n: int) -> bytes:
        return bytes(self.ddr.data[at : at + n])


def wrong_runs(got: bytes, want: bytes, unit: int = 2) -> list[tuple[int, int]]:
    """(offset, length) in bytes of every stretch of wrong samples of `unit` bytes each."""
    runs: list[tuple[int, int]] = []
    for i in range(0, len(want), unit):
        if got[i : i + unit] != want[i : i + unit]:
            if runs and sum(runs[-1]) == i:
                runs[-1] = (runs[-1][0], runs[-1][1] + unit)
            else:
                runs.append((i, unit))
    return runs
