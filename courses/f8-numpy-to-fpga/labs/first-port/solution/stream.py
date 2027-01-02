# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The streaming version: one sample in, one sample out, and an explicit memory.

Reference answer for F8 module 1.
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
        self.d2 = self.d1
        self.d1 = x
        return y


class BlockFilter:
    """The same filter on blocks of any size, as a DMA buffer would deliver them."""

    def __init__(self) -> None:
        self.history = np.zeros(2, dtype=np.int64)  # oldest first

    def process(self, block: np.ndarray) -> np.ndarray:
        padded = np.concatenate([self.history, np.asarray(block, dtype=np.int64)])
        self.history = padded[-2:]
        return (padded[2:] + 2 * padded[1:-1] + padded[:-2]) // 4
