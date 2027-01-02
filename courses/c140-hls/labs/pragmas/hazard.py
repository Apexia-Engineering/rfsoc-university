#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What the hardware does when a DEPENDENCE pragma promises something that is not true.

    python3 hazard.py

The histogram of module 4 as a pipeline with an II of 1: a count is read in one clock and
written back in the next one. If the next sample wants the same bin it reads the old count, and
one of the two increments is lost. The C simulation cannot show this, since
there every iteration ends before the next one begins.
"""
from __future__ import annotations

import numpy as np


def pipeline(x: np.ndarray, bins: int = 256, gap: int = 1, ii: int = 1) -> np.ndarray:
    """Counts after the pipeline has run. A read sees a write that happened in an earlier clock."""
    count = np.zeros(bins, dtype=np.int64)
    due: list[tuple[int, int, int]] = []       # (clock, bin, value) of writes on their way
    for n, b in enumerate(x):
        clock = n * ii
        while due and due[0][0] < clock:
            _, where, value = due.pop(0)
            count[where] = value
        due.append((clock + gap, int(b), count[b] + 1))
    for _, where, value in due:
        count[where] = value
    return count


def signals(n: int = 4096) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(1)
    t = np.arange(n)
    return {
        "every value in turn": t % 256,
        "random": rng.integers(0, 256, n),
        "slow sine": np.rint(128 + 100 * np.sin(2 * np.pi * 3 * t / n)).astype(int),
        "constant": np.full(n, 77),
    }


def main() -> None:
    print("input                 samples   counted at II 1   counted at II 2")
    for name, x in signals().items():
        print(f"{name:<20}  {len(x):>7}   {pipeline(x).sum():>15}   {pipeline(x, ii=2).sum():>15}")


if __name__ == "__main__":
    main()
