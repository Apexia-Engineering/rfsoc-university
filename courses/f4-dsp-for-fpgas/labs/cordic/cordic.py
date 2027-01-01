#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 5: a bit-true CORDIC rotator, and what each extra stage buys.

    python3 cordic.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fx  # noqa: E402

STAGES = 16
GUARD = 4      # extra low bits inside, so that 16 truncated shifts do not reach the output
ANGLE_W = 20   # a full turn is 2**ANGLE_W
PHASE_W = 16   # the phase input: a full turn is 2**PHASE_W


def gain(stages: int = STAGES) -> float:
    """Each stage stretches the vector by sqrt(1 + 4**-i). The product settles at 1.6468."""
    return math.prod(math.sqrt(1 + 4.0**-i) for i in range(stages))


def angle_table(stages: int = STAGES) -> list[int]:
    return [round(math.atan(2.0**-i) / (2 * math.pi) * 2**ANGLE_W) for i in range(stages)]


def reach_deg(stages: int = STAGES) -> float:
    """The largest angle the stages can add up to."""
    return math.degrees(sum(math.atan(2.0**-i) for i in range(stages)))


def rotate(x, y, phase, stages: int = STAGES) -> tuple[np.ndarray, np.ndarray]:
    """(x + jy) * gain * exp(j * phase), with 16-bit x and y, as the hardware computes it."""
    x = np.asarray(x, dtype=np.int64) << GUARD
    y = np.asarray(y, dtype=np.int64) << GUARD
    z = np.asarray(phase, dtype=np.int64) << (ANGLE_W - PHASE_W)
    z = fx.wrap(z, ANGLE_W)
    # Half a turn first if the angle is outside +-90 degrees: the stages only reach 99.9.
    far = (z >= 2 ** (ANGLE_W - 2)) | (z < -(2 ** (ANGLE_W - 2)))
    x, y, z = np.where(far, -x, x), np.where(far, -y, y), np.where(far, fx.wrap(z + 2 ** (ANGLE_W - 1), ANGLE_W), z)
    for i, a in enumerate(angle_table(stages)):
        up = z >= 0
        dx, dy = x >> i, y >> i
        x, y, z = np.where(up, x - dy, x + dy), np.where(up, y + dx, y - dx), np.where(up, z - a, z + a)
    return fx.rshift(x, GUARD, "half_up"), fx.rshift(y, GUARD, "half_up")


def error_db(stages: int, n: int = 20000, seed: int = 1) -> float:
    """RMS error of the rotated vector against the exact one, relative to its length."""
    rng = np.random.default_rng(seed)
    phase = rng.integers(0, 2**PHASE_W, n)
    amp, ang = 32000, rng.uniform(0, 2 * np.pi, n)
    x, y = np.rint(amp * np.cos(ang)).astype(np.int64), np.rint(amp * np.sin(ang)).astype(np.int64)
    gx, gy = rotate(x, y, phase, stages)
    exact = (x + 1j * y) * gain(stages) * np.exp(2j * np.pi * phase / 2**PHASE_W)
    err = gx + 1j * gy - exact
    return float(10 * np.log10(np.mean(np.abs(err) ** 2) / np.mean(np.abs(exact) ** 2)))


def main() -> None:
    print(f"reach {reach_deg():.2f} degrees")
    print("stages     gain   last angle   error")
    for n in (4, 6, 8, 10, 12, 14, 16):
        print(f"{n:6d}  {gain(n):.5f}   {math.degrees(math.atan(2.0 ** -(n - 1))):7.4f} deg  {error_db(n):6.1f} dB")


if __name__ == "__main__":
    main()
