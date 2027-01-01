# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The golden model of round_gain. Yours to fix.

It says what the block is meant to do, roughly: multiply, round, clip. Read the specification at
the top of rtl/round_gain.sv again. Which way does the hardware round a tie, and which way does
np.round? Write the model in integers, so that it gives exactly the hardware's answer.
"""
import numpy as np


def model(x, g):
    """What the hardware must give for samples x (Q1.15) and gains g (Q2.14), as integers."""
    return np.clip(np.round(x * (g / 16384)), -32768, 32767).astype(np.int64)
