# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Fit a spectrum to the screen without losing a line: the reference answer."""
from __future__ import annotations

import numpy as np


def every_nth(x, y, columns: int):
    """Keep one point in k. Fast, short and wrong: here to compare with."""
    k = max(1, -(-len(y) // columns))
    return np.asarray(x)[::k], np.asarray(y)[::k]


def thin_peak(x, y, columns: int):
    """At most `columns` points. Each is the strongest bin of its group, at that bin's own x."""
    x, y = np.asarray(x), np.asarray(y)
    k = max(1, -(-len(y) // columns))        # bins per column, rounded up
    if k == 1:
        return x, y
    full = len(y) // k
    block = y[:full * k].reshape(full, k)
    keep = np.arange(full) * k + block.argmax(axis=1)
    if full * k < len(y):
        keep = np.append(keep, full * k + int(np.argmax(y[full * k:])))
    return x[keep], y[keep]
