#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Ten-second checks on a capture, before you believe its spectrum.

    python3 capture_check.py capture.npy            16-bit samples, real or I/Q interleaved
    python3 capture_check.py --demo repeat          a capture that read the same buffer eight times
    python3 capture_check.py --demo counter         a test pattern with a hole in it
    python3 capture_check.py --demo good            nothing wrong

It looks for stretches that repeat exactly, for lanes that are stuck, for clipping, and, with a
counter as the test pattern, for missing samples. 230 module 4.
"""
from __future__ import annotations

import argparse

import numpy as np


def find_repeat(x: np.ndarray, block: int = 512) -> int | None:
    """The shortest distance at which the capture repeats itself exactly, or None.

    Real samples carry noise, so 512 of them never come twice. If they do, one buffer was read twice.
    """
    first = x[:block]
    for at in np.flatnonzero(x[1: len(x) - block + 1] == first[0]) + 1:
        if np.array_equal(x[at: at + block], first):
            return int(at)
    return None


def stuck_lanes(x: np.ndarray, lanes: int = 8) -> list[int]:
    rows = x[: len(x) // lanes * lanes].reshape(-1, lanes)
    return [k for k in range(lanes) if (rows[:, k] == rows[0, k]).all()]


def counter_holes(x: np.ndarray) -> list[tuple[int, int]]:
    """For a 16-bit counter pattern: (position, samples missing there) for each jump."""
    step = np.diff(x.astype(np.int64)) % 65536
    at = np.flatnonzero(step != 1)
    return [(int(k) + 1, int(step[k]) - 1) for k in at]


def check(x: np.ndarray, counter: bool = False) -> list[str]:
    if counter:                                                # a counter repeats and wraps on purpose
        holes = counter_holes(x)
        return [f"{len(holes)} hole(s) in the counter: " + ", ".join(f"{n} samples missing at {k}" for k, n in holes[:5])
                if holes else "the counter never skips"]
    out = []
    r = find_repeat(x)
    out.append(f"repeats exactly every {r} samples: the same buffer was read more than once" if r else "no exact repeat")
    s = stuck_lanes(x)
    out.append(f"lanes that never change: {s}" if s else "every lane moves")
    clipped = np.mean((x >= 32764) | (x == -32768))            # 14-bit samples sit in the top bits
    out.append(f"{clipped:.2%} of samples are at full scale" if clipped else "nothing at full scale")
    return out


def demo(kind: str) -> np.ndarray:
    rng = np.random.default_rng(230)
    n = 1 << 16
    if kind == "counter":
        c = np.arange(n + 4096)
        return np.delete(c, slice(40000, 44096)).astype(np.uint16).astype(np.int16)
    k = np.arange(n)
    x = np.round((4000 * np.cos(2 * np.pi * 1065 / 8192 * k) + rng.normal(0, 40, n)) / 4).astype(np.int16) * 4
    return np.tile(x[: n // 8], 8) if kind == "repeat" else x


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?")
    ap.add_argument("--demo", choices=["good", "repeat", "counter"])
    ap.add_argument("--counter", action="store_true", help="the capture should be a 16-bit counter")
    a = ap.parse_args()
    if not a.file and not a.demo:
        ap.error("give a .npy file or --demo")
    x = demo(a.demo) if a.demo else np.load(a.file).ravel().astype(np.int16)
    print(f"{len(x)} samples")
    for line in check(x, a.counter or a.demo == "counter"):
        print("  " + line)


if __name__ == "__main__":
    main()
