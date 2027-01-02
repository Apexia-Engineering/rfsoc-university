# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A power meter that adds 65,536 squares in a 48-bit accumulator, at three signal levels.

    python3 power_meter.py

The arithmetic is that of mac with a = b = the sample: 18-bit signed samples, a 48-bit signed sum
that wraps. The input is a simulated tone.
"""
import math

TERMS = 65_536


def wrap48(x: int) -> int:
    """Keep the lowest 48 bits and read them as a signed number, as the register does."""
    return ((x + (1 << 47)) % (1 << 48)) - (1 << 47)


def power_sum(amplitude: int, terms: int = TERMS) -> tuple[int, int]:
    """(what the register shows, the true sum) for a tone of this amplitude."""
    x = [round(amplitude * math.sin(2 * math.pi * 1021 * n / terms)) for n in range(terms)]
    true = sum(v * v for v in x)
    return wrap48(true), true


if __name__ == "__main__":
    print("time    largest sample   sum of 65,536 squares")
    for t, a in (("10:01", 3_200), ("10:02", 41_000), ("10:03", 80_000)):
        print(f"{t}   {a:>14,}   {power_sum(a)[0]:>21,}")
