# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Turn the TDATA words of an RF data converter stream into samples."""
from __future__ import annotations

import numpy as np


def unpack(beats: list[int], words: int) -> np.ndarray:
    """Samples in time order from a list of TDATA values, `words` 16-bit words per beat.

    The oldest sample is in the lowest 16 bits. Each word is a signed 16-bit number.
    """
    # Your code. This version has two mistakes: it takes the words of each beat from the top
    # down, and it reads them as unsigned numbers.
    out = []
    for b in beats:
        out += [b >> 16 * (words - 1 - i) & 0xFFFF for i in range(words)]
    return np.array(out)


def unpack_iq(beats: list[int], words: int) -> np.ndarray:
    """Complex samples from an interleaved stream: I in the even words, Q in the odd ones."""
    x = unpack(beats, words).astype(np.float64)
    return x[0::2] + 1j * x[1::2]


def dbfs(x: np.ndarray) -> float:
    """RMS level against a full-scale sine, for samples in 16-bit words."""
    rms = np.sqrt(np.mean(np.abs(x.astype(np.complex128)) ** 2))
    return float(20 * np.log10(rms / (32768 / np.sqrt(2))))
