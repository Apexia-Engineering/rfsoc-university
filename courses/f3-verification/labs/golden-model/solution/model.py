# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The golden model of round_gain, in exact integer arithmetic (reference answer)."""
import numpy as np


def model(x, g):
    """What the hardware must give for samples x (Q1.15) and gains g (Q2.14), as integers."""
    product = np.asarray(x, dtype=np.int64) * np.asarray(g, dtype=np.int64)
    return np.clip((product + 8192) >> 14, -32768, 32767)


def exact(x, g):
    """The true answer before rounding, in output steps. A float holds it without error."""
    return np.asarray(x, dtype=np.int64) * np.asarray(g, dtype=np.int64) / 16384
