# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What to send to cmult, and what counts as having sent enough. Yours to finish.

`make test` says that the coverage is 100 %. `make grade` says that two bugs got through. Both are
true. Coverage is measured against the list of cases below, and the list is too short.
"""
from fcov import Coverage, Cross, Point  # noqa: F401  (you will need Cross)

LOW, HIGH = -32768, 32767


def pick(rng):
    """One input. Step 2: make the values where something can go wrong turn up often."""
    return rng.randint(LOW, HIGH)


def clip_kind(v):
    return "high" if v == HIGH else "low" if v == LOW else "inside"


def make_coverage():
    """Step 1: add points for ar, ai, br and bi. Which values does a multiplier treat as special?
    Then cross the four. Watch the coverage drop, and then change pick() until it closes again."""
    return Coverage(
        Point("pr", clip_kind, ["low", "inside", "high"]),
        Point("pi", clip_kind, ["low", "inside", "high"]),
    )
