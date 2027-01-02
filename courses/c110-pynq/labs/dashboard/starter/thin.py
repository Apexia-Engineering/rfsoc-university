# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Fit a spectrum to the screen without losing a line.

Your job: thin_peak(). A plot 1000 pixels wide cannot show 4096 points, so several bins share a
column. Whatever you do with them, a one-bin tone must still be there at the right level.
"""
from __future__ import annotations

import numpy as np


def every_nth(x, y, columns: int):
    """Keep one point in k. Fast, short and wrong: here to compare with."""
    k = max(1, -(-len(y) // columns))
    return np.asarray(x)[::k], np.asarray(y)[::k]


def thin_peak(x, y, columns: int):
    """At most `columns` points. Each is the strongest bin of its group, at that bin's own x.

    - The groups are neighbours in order, they cover every bin, and the last may be short.
    - If there are no more points than columns, return them all.
    - A bin may hold -inf (a power of zero). It loses to any number.
    """
    return every_nth(x, y, columns)          # TODO: replace this
