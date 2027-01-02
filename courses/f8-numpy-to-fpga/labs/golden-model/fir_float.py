# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The NumPy you start from: a 31-tap low-pass filter, in floating point.

The gain is 1 dB down at 0.09 of the sample rate and more than 50 dB down from
0.18 up. This is the "it works in Python" version that modules 2 to 7 turn into hardware.
"""
from __future__ import annotations

import numpy as np

N_TAPS = 31
CUTOFF = 0.12  # as a fraction of the sample rate


def design() -> np.ndarray:
    """A windowed-sinc low-pass with a Hamming window and a gain of 1 at DC."""
    n = np.arange(N_TAPS) - (N_TAPS - 1) / 2
    h = 2 * CUTOFF * np.sinc(2 * CUTOFF * n) * np.hamming(N_TAPS)
    return h / h.sum()


def fir_float(x: np.ndarray, h: np.ndarray | None = None) -> np.ndarray:
    """Causal filter: y[n] uses x[n] and earlier samples, with zeros before x[0]."""
    h = design() if h is None else h
    return np.convolve(x, h)[: len(x)]
