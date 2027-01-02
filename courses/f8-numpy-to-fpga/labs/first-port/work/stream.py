# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The streaming version: one sample in, one sample out, and an explicit memory.

Your turn. Both classes run, and both are wrong in a way that is easy to make
when you move from arrays to streams.

  1. Smooth3.step: the filter needs the previous sample and the one before it.
     Look at what d2 holds after two steps.
  2. BlockFilter.process: cutting a recording into blocks must not change the
     answer. What does the filter have to remember between two calls?

Then run `make test`.
"""
from __future__ import annotations

import numpy as np


class Smooth3:
    """The smoothing filter as hardware sees it: two registers and some arithmetic."""

    def __init__(self) -> None:
        self.d1 = 0  # the previous sample
        self.d2 = 0  # the one before that

    def step(self, x: int) -> int:
        """One clock: compute from the old registers, then load the new values."""
        y = (x + 2 * self.d1 + self.d2) // 4
        self.d1 = x                                       # TODO: Python runs these two
        self.d2 = self.d1                                 # lines one after the other
        return y


class BlockFilter:
    """The same filter on blocks of any size, as a DMA buffer would deliver them."""

    def __init__(self) -> None:
        pass                                              # TODO: what must survive a call?

    def process(self, block: np.ndarray) -> np.ndarray:
        padded = np.concatenate([np.zeros(2, dtype=np.int64), np.asarray(block, dtype=np.int64)])
        return (padded[2:] + 2 * padded[1:-1] + padded[:-2]) // 4
