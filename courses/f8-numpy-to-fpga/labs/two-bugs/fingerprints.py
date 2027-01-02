# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What eight samples look like through nine different mistakes.

    python3 fingerprints.py

Each line models one bug in Python integers, with the same eight inputs and, where
it says so, one empty clock after the third sample. Keep the table: most wrong
filters you will meet are one of these.
"""
from __future__ import annotations

X = [127, 127, 127, -128, -128, -128, 0, 0]


def wrap(v: int, bits: int) -> int:
    """Keep the low bits and read them as a signed number, as a register does."""
    v &= (1 << bits) - 1
    return v - (1 << bits) if v >> (bits - 1) else v


def run(out, x=X, init=(0, 0), gap=None) -> list[int]:
    """Stream x through the two delay registers. `gap` is a value shifted in by mistake."""
    d1, d2, y = *init, []
    for n, v in enumerate(x):
        if n == 3 and gap is not None:
            d1, d2 = gap, d1
        y.append(out(v, d1, d2))
        d1, d2 = v, d1
    return y


def floor4(a, b, c):
    return (a + 2 * b + c) // 4


def table() -> dict[str, list[int]]:
    return {
        "correct": run(floor4),
        "rounds toward zero": run(lambda a, b, c: int((a + 2 * b + c) / 4)),
        "rounds to nearest": run(lambda a, b, c: (a + 2 * b + c + 2) >> 2),
        "logical shift, no sign": run(lambda a, b, c: wrap(((a + 2 * b + c) & 0x3FF) >> 2, 8)),
        "sum kept in 9 bits": run(lambda a, b, c: wrap(a + 2 * b + c, 9) >> 2),
        "sum kept in 8 bits": run(lambda a, b, c: wrap(a + 2 * b + c, 8) >> 2),
        "delay line shifts in gap": run(floor4, gap=0),
        "old sample in d1, d2": run(floor4, init=(50, 50)),
        "one clock late": [0] + run(floor4)[:-1],
        "middle tap not doubled": run(lambda a, b, c: (a + b + c) // 4),
    }


if __name__ == "__main__":
    good = table()["correct"]
    print(f"{'':26}" + "".join(f"{f'y[{n}]':>6}" for n in range(8)))
    for name, y in table().items():
        print(f"{name:26}" + "".join(f"{v:>6}" if v == g else f"{f'*{v}':>6}" for v, g in zip(y, good)))
