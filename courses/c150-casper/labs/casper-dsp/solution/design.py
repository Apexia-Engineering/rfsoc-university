# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""One answer to starter/design.py."""
from math import log10

from casper_dsp import min_sync_period


def tone_gain_db(stages: int, shift: int) -> float:
    ones = bin(shift & ((1 << stages) - 1)).count("1")
    return 20 * log10(2) * (stages - ones)


def schedule_for_noise(stages: int) -> int:
    return sum(1 << s for s in range(0, stages, 2))          # bit 0 is the first stage


def sync_ok(period: int, size: int, inputs: int, taps: int = 1, acc_len: int = 1, real: bool = False) -> bool:
    return period > 0 and period % min_sync_period(size, inputs, taps, acc_len, real) == 0


def accumulator_floor_dbfs(acc_bin_pt: int) -> float:
    return -10 * log10(2) * acc_bin_pt                       # one unit is 2^-acc_bin_pt, and it is a power
