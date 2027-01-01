#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A 1,024-word memory with one thing wrong at a time, and what memtest.py reads back from it.

    python3 faults.py
"""
import memtest


class Ram:
    """A block RAM behind an AXI BRAM controller, as software sees it."""

    def __init__(self, words: int = 1024):
        self.words, self.mem = words, [0] * words

    def index(self, offset: int) -> int:
        return offset // 4 % self.words

    def write(self, offset: int, value: int) -> None:
        self.mem[self.index(offset)] = value

    def read(self, offset: int) -> int:
        return self.mem[self.index(offset)]


class LateOutput(Ram):
    """The RAM has an output register that the controller does not know about, so each read returns
    what the one before it fetched."""

    last = 0

    def read(self, offset):
        self.last, now = super().read(offset), self.last
        return now


class ByteAddressAsWord(Ram):
    """Address bits 9 to 0 of the controller went to the RAM, where bits 11 to 2 belong."""

    def index(self, offset):
        return offset % self.words


class BytesReversed(Ram):
    """One side numbers the bytes of a word from the other end."""

    def read(self, offset):
        return memtest.swap_bytes(super().read(offset))


class HalvesSwapped(Ram):
    def read(self, offset):
        return memtest.swap_halves(super().read(offset))


class NoWriteEnable(Ram):
    def write(self, offset, value):
        pass


class StuckBit(Ram):
    def read(self, offset):
        return super().read(offset) & ~(1 << 5)


FAULTS = [Ram, LateOutput, ByteAddressAsWord, BytesReversed, HalvesSwapped, NoWriteEnable, StuckBit]

if __name__ == "__main__":
    shown = (0, 1, 2, 3, 4, 8, 1023)
    print("offset    " + " ".join(f"{4 * k:>8X}" for k in shown))
    for kind in FAULTS:
        got = memtest.read_back(kind(), 1024)
        print("read      " + " ".join(f"{got[k]:08X}" for k in shown) + f"   {memtest.diagnose(got)}")
