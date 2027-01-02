# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 2: a clock-by-clock model of the multiply-accumulate in this lab.

The registers have the names AMD's UG579 gives them. step() is one rising clock
edge: every register takes its new value from the values before the edge.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import fx


@dataclass
class Dsp48Mac:
    rnd: int = 0
    a1: int = 0      # AREG = 1
    d1: int = 0      # DREG = 1
    ad: int = 0      # ADREG = 1, the 27-bit pre-adder result
    b1: int = 0      # BREG = 2, so B waits for the pre-adder
    b2: int = 0
    m: int = 0       # MREG = 1, 45 bits
    p: int = 0       # PREG = 1, 48 bits
    first: list[int] = field(default_factory=lambda: [0, 0, 0])
    last: list[int] = field(default_factory=lambda: [0, 0, 0, 0])

    def step(self, a: int, d: int, b: int, first: int = 0, last: int = 0) -> tuple[int, int]:
        """One clock edge. Returns (P, done) as they stand after it."""
        self.p = int(fx.wrap(self.m + (self.rnd if self.first[2] else self.p), 48))
        self.m = self.ad * self.b2                     # never overflows: 27 + 18 = 45 bits
        self.ad = int(fx.wrap(self.a1 + self.d1, 27))  # the pre-adder has no saturation
        self.b2, self.b1 = self.b1, b
        self.a1, self.d1 = a, d
        self.first = [first, *self.first[:2]]
        self.last = [last, *self.last[:3]]
        return self.p, self.last[3]


def dot(a: list[int], d: list[int], b: list[int], rnd: int = 0) -> int:
    """What the block computes, with no clock in sight."""
    return int(fx.wrap(rnd + sum(int(fx.wrap(x + y, 27)) * z for x, y, z in zip(a, d, b)), 48))
