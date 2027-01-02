# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Why feedback is hard to speed up: rewrite a recursive filter, and its bits change.

    python3 lookahead.py

y[n] = x[n] + a y[n-1] needs the last output before it can start the next. The
rewritten form y[n] = x[n] + a x[n-1] + a^2 y[n-2] needs only the one before
that, which gives the hardware two clocks for the loop. With real numbers the two
are the same filter. With rounding they are not the same bits.
"""
from __future__ import annotations

import numpy as np

FRAC = 15
A, A2 = round(0.9 * 2**FRAC), round(0.81 * 2**FRAC)


def scaled(v: int) -> int:
    return (v + (1 << (FRAC - 1))) >> FRAC


def one_step(x: list[int]) -> list[int]:
    y, out = 0, []
    for v in x:
        y = v + scaled(A * y)
        out.append(y)
    return out


def two_step(x: list[int]) -> list[int]:
    y1 = y2 = before = 0
    out = []
    for v in x:
        y1, y2 = v + scaled(A * before) + scaled(A2 * y2), y1
        before = v
        out.append(y1)
    return out


if __name__ == "__main__":
    x = np.random.default_rng(0).integers(-2000, 2000, size=4000).tolist()
    d = np.array(one_step(x)) - np.array(two_step(x))
    print(f"{np.mean(d != 0) * 100:.0f} % of {len(d)} outputs differ, by {np.abs(d).max()} at most")
