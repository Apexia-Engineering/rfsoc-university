# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The array version: a three-point smoothing filter over a whole recording at once."""
from __future__ import annotations

import numpy as np


def smooth(x: np.ndarray) -> np.ndarray:
    """y[n] = (x[n] + 2 x[n-1] + x[n-2]) // 4, with zeros before the first sample."""
    x = np.asarray(x, dtype=np.int64)
    padded = np.concatenate([np.zeros(2, dtype=np.int64), x])
    return (padded[2:] + 2 * padded[1:-1] + padded[:-2]) // 4
