#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""How many registers a second can Python reach?

    python3 rate.py                       laptop: the cost of Python alone, on plain memory
    python3 rate.py --board               board, as root, base overlay loaded: real registers

--board reads the LED GPIO's direction register and writes the same value back, which changes
nothing. On a laptop the "registers" are a NumPy array, so there is no bus in the numbers: they are
the floor that Python itself sets. If pynq is installed, its own MMIO class is timed; otherwise the
fake one, which makes the same checks.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fakehw"))
IQ_RATE = 2457.6e6  # complex samples a second from one base overlay channel
IQ_BYTES = 4  # 16-bit I and 16-bit Q


class PlainMemory:
    """Stands in for a pynq.Device: 'registers' that are ordinary memory."""

    def has_capability(self, cap: str) -> bool:
        return cap == "MEMORY_MAPPED"

    def mmap(self, base: int, length: int) -> np.ndarray:
        return np.zeros(length // 4, dtype=np.uint32)


def plain_mmio(length: int = 0x1000):
    try:
        from pynq import MMIO

        return MMIO(0, length, device=PlainMemory()), "pynq.MMIO on plain memory"
    except (ImportError, RuntimeError):
        from fakehw import MMIO as FakeMMIO

        mmio = FakeMMIO.__new__(FakeMMIO)
        mmio.array = np.zeros(length // 4, dtype=np.uint32)
        return mmio, "fakehw.MMIO on plain memory"


def per_call(action, calls: int = 200, batches: int = 100) -> float:
    """Best time per call in seconds: the batch that the rest of the machine disturbed least."""
    best = float("inf")
    for _ in range(batches):
        start = time.perf_counter()
        for _ in range(calls):
            action()
        best = min(best, time.perf_counter() - start)
    return best / calls


def measure(mmio, offset: int, words: int, batches: int = 100) -> dict[str, float]:
    """Seconds per 32-bit word for three ways to reach registers."""
    value = mmio.read(offset)
    array = mmio.array
    return {
        "mmio.read()": per_call(lambda: mmio.read(offset), 200, batches),
        "mmio.write()": per_call(lambda: mmio.write(offset, value), 200, batches),
        f"mmio.array[0:{words}]": per_call(lambda: np.array(array[0:words]), 20, batches) / words,
    }


def table(rows: dict[str, float]) -> str:
    lines = [f"{'method':22}{'per word':>11}{'rate':>13}   {'4096 I/Q samples take':>22}"]
    for name, t in rows.items():
        lines.append(f"{name:22}{t * 1e9:8.1f} ns{4 / t / 1e6:9.2f} MB/s   {4096 * IQ_BYTES / 4 * t * 1e3:16.3f} ms")
    lines.append(f"{'one RF-ADC channel':22}{'':11}{IQ_RATE * IQ_BYTES / 1e6:9.1f} MB/s   {4096 / IQ_RATE * 1e3:16.4f} ms")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--board", action="store_true")
    ap.add_argument("--address", type=lambda s: int(s, 0), default=0x8004_0000, help="base overlay leds_gpio")
    args = ap.parse_args()
    if args.board:
        from pynq import MMIO

        mmio, what, offset, words = MMIO(args.address, 0x1000), f"real registers at 0x{args.address:X}", 0x4, 4
    else:
        (mmio, what), offset, words = plain_mmio(), 0, 1024
    print(what)
    print(table(measure(mmio, offset, words)))


if __name__ == "__main__":
    main()
