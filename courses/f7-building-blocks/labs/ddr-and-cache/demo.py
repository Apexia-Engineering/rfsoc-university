#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What a stale buffer looks like: two captures into the same buffer, with no cache care.

The processor reads the first capture. Then it does some other work, which pushes part of the
buffer out of its cache. Then the DMA writes the second capture, and the processor reads again.
"""
from __future__ import annotations

from array import array

from soc import Cpu, Ddr, Dma, wrong_runs

BUF, N = 0x4000, 2048


def ramp(first: int, n: int = N // 2) -> bytes:
    """Consecutive 16-bit samples, so a wrong one is easy to see."""
    return array("H", [(first + i) & 0xFFFF for i in range(n)]).tobytes()


def main() -> None:
    ddr = Ddr(1 << 18)
    cpu, dma = Cpu(ddr), Dma(ddr)
    dma.to_memory(BUF, ramp(0x1000))
    cpu.read(BUF, N)
    for line in (1, 2, 5, 9, 10, 11, 20, 27):  # other work, which happens to use these cache sets
        for k in range(1, 6):
            cpu.read(BUF + 64 * line + k * 8192, 1)
    dma.to_memory(BUF, ramp(0x8000))
    got, want = cpu.read(BUF, N), ramp(0x8000)

    samples = array("H", got)
    for i in range(0, 112, 8):
        print(f"{i:4}: " + " ".join(f"{s:04x}" for s in samples[i : i + 8]))
    print("...")
    runs = wrong_runs(got, want)
    print(f"{sum(n for _, n in runs)} of {N} bytes are old, in {len(runs)} runs")
    print("run lengths in bytes:", ", ".join(str(n) for _, n in runs))
    cpu.invalidate(BUF, N)
    print("after invalidate:", "all new" if cpu.read(BUF, N) == want else "still wrong")


if __name__ == "__main__":
    main()
