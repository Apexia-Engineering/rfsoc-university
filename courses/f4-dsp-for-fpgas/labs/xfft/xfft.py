#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 6: talk to the AMD FFT core (PG109, version 9.1 of the core) from Python.

    python3 xfft.py --points 1024                          the safe schedule, packed
    python3 xfft.py --points 1024 --schedule 2 2 2 2 2     your own, last stage pair first

Every rule here is from PG109. Scaling schedules are written the way PG109 writes
them: the last pair of stages on the left, the first pair on the right.
"""
from __future__ import annotations

import argparse
import math

import numpy as np


def pad8(value: int, width: int) -> tuple[int, int]:
    """(value, width) with the width taken up to the next multiple of 8."""
    return value, (width + 7) // 8 * 8


def config_word(points: int, schedule: list[int] | None = None, forward: bool = True, *, runtime_length: int | None = None,
                cp_len: int | None = None) -> tuple[int, int]:
    """(s_axis_config_tdata, its width) for one channel of a Pipelined Streaming core.

    `schedule` has one value per pair of radix-2 stages; None for a core without
    scaled arithmetic. `runtime_length` is the transform length to ask for, and is
    given only if the core was built with a run-time length. `cp_len` is given only
    if it was built with cyclic prefix insertion.
    """
    bits = int(math.log2(points))
    fields: list[tuple[int, int]] = []           # (value, width), from the least significant end
    if runtime_length is not None:
        fields.append(pad8(int(math.log2(runtime_length)), 5))
    if cp_len is not None:
        # The core reads the top bits of the field, so a shorter transform needs the value moved up.
        shift = bits - int(math.log2(runtime_length or points))
        fields.append(pad8(cp_len << shift, bits))
    fields.append((int(forward), 1))
    if schedule is not None:
        check_schedule(points, schedule)
        value = 0
        for s in schedule:                       # the first pair of stages ends up lowest
            value = value << 2 | s
        fields.append((value, 2 * len(schedule)))
    word = width = 0
    for v, w in fields:
        word |= v << width
        width += w
    return pad8(word, width)


def check_schedule(points: int, schedule: list[int]) -> None:
    bits = int(math.log2(points))
    pairs = math.ceil(bits / 2)
    if len(schedule) != pairs:
        raise ValueError(f"{points} points need {pairs} values, one per pair of stages, not {len(schedule)}")
    if any(s not in (0, 1, 2, 3) for s in schedule):
        raise ValueError("each value is a shift of 0 to 3 bits")
    if bits % 2 and schedule[0] > 1:
        raise ValueError("an odd number of stages leaves one stage in the last group: its value is 0 or 1")


def safe_schedule(points: int) -> list[int]:
    """The schedule PG109 calls conservative: it cannot overflow, whatever the input."""
    bits = int(math.log2(points))
    s = [2] * math.ceil(bits / 2)
    if bits % 2:
        s[0] = 1
    s[-1] = 3
    return s


def default_schedule(points: int) -> list[int]:
    """What the core uses if you never configure it: a total of 1/N."""
    s = safe_schedule(points)
    s[-1] = 2
    return s


def gain(points: int, schedule: list[int]) -> float:
    """What a complex tone of amplitude 1, on a bin, comes out as: N over 2**(sum of the shifts)."""
    return points / 2 ** sum(schedule)


def pack_samples(x: np.ndarray, width: int = 16) -> list[int]:
    """Complex integers to s_axis_data_tdata words: real part low, each part padded to bytes."""
    lane = (width + 7) // 8 * 8
    mask = (1 << lane) - 1
    return [(int(v.imag) & mask) << lane | (int(v.real) & mask) for v in x]


def unpack_samples(words: list[int], width: int = 16) -> np.ndarray:
    lane = (width + 7) // 8 * 8

    def signed(v: int) -> int:
        v &= (1 << lane) - 1
        return v - (1 << lane) if v >> (lane - 1) else v

    return np.array([signed(w) + 1j * signed(w >> lane) for w in words])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--points", type=int, default=1024)
    ap.add_argument("--schedule", type=int, nargs="+")
    ap.add_argument("--inverse", action="store_true")
    a = ap.parse_args()
    for name, s in ([("yours", a.schedule)] if a.schedule else [("safe", safe_schedule(a.points)), ("default", default_schedule(a.points))]):
        word, width = config_word(a.points, s, not a.inverse)
        print(f"{name:8s} {s}  shifts {sum(s)} bits  s_axis_config_tdata = {width}'h{word:0{width // 4}X}  "
              f"tone gain {gain(a.points, s):g} ({20 * math.log10(gain(a.points, s)):+.1f} dB)")


if __name__ == "__main__":
    main()
