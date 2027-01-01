# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Four design decisions for a CASPER spectrometer. Fill in the functions, then run `make test`.

The tests run your answers through the bit-accurate model in casper_dsp.py.
"""
from casper_dsp import min_sync_period  # noqa: F401  (you will want it for sync_ok)


def tone_gain_db(stages: int, shift: int) -> float:
    """How much an FFT raises a tone that sits in the middle of a channel, in dB.

    Every stage doubles the tone's amplitude. Every 1 in the lowest `stages` bits of shift halves it.
    """
    raise NotImplementedError


def schedule_for_noise(stages: int) -> int:
    """A shift schedule for a signal that looks like noise.

    Noise grows by the square root of 2 in each stage, so halving after every SECOND stage keeps its
    level the same all the way. Start with the first stage. Remember which bit the first stage is.
    """
    raise NotImplementedError


def sync_ok(period: int, size: int, inputs: int, taps: int = 1, acc_len: int = 1, real: bool = False) -> bool:
    """Is this sync period, in clocks, one that no block will notice?"""
    raise NotImplementedError


def accumulator_floor_dbfs(acc_bin_pt: int) -> float:
    """The smallest power that a simple_bram_vacc with this binary point can still add, in dBFS."""
    raise NotImplementedError
