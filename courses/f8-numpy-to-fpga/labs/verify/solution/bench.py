# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The three decisions that make a testbench worth running.

Reference answer for F8 module 5.
"""
from __future__ import annotations

import random

PARTS = ["impulse", "step", "worst", "tone", "ties", "noise"]  # everything the golden model froze


def beats(x: list[int], rng: random.Random) -> list[int | None]:
    """The samples with empty clocks (None) between some of them: none, one or several."""
    out: list[int | None] = []
    for v in x:
        while rng.random() < 0.25:
            out.append(None)
        out.append(v)
    return out


def check(got: list[int], want: list[int]) -> None:
    """Compare the outputs that arrived with the golden ones."""
    assert want, "the golden output is empty, so this test would prove nothing"
    bad = [n for n, (g, w) in enumerate(zip(got, want)) if g != w]
    note = ""
    for lag in (1, -1, 2, -2):                             # a latency mistake matches at another lag
        a, b = (got[lag:], want) if lag > 0 else (got, want[-lag:])
        if bad and len(a) > 20 and all(g == w for g, w in zip(a, b)):
            note = f" Every value matches {abs(lag)} place(s) {'later' if lag > 0 else 'earlier'}: look at the latency, not the math."
    assert not bad, f"{len(bad)} of {min(len(got), len(want))} outputs differ, first at {bad[0]}: got {got[bad[0]]}, want {want[bad[0]]}.{note}"
    assert len(got) == len(want), f"{len(got)} outputs arrived for {len(want)} samples sent"
