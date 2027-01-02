# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""From measured tones to the numbers the hardware needs, and when to do it again. Reference answer."""
from __future__ import annotations

import fd
import numpy as np

NT = 16                      # taps in each channel's cfir
BAND = 0.33                  # fit the taps up to this fraction of the sample rate


def describe(f_mhz, ratio, fc):
    """Fit one channel's ratio to the reference with four numbers.

    Returns (gain_db, slope_db_per_mhz, phase_deg, delay_us): straight lines through the level in dB
    and through the unwrapped phase, both taken at fc. Delays in microseconds make MHz times delay a
    number of cycles.
    """
    df = np.asarray(f_mhz) - fc
    slope_db, gain_db = np.polyfit(df, 20 * np.log10(np.abs(ratio)), 1)
    slope, phase = np.polyfit(df, np.unwrap(np.angle(ratio)), 1)
    return gain_db, slope_db, np.degrees(phase), -slope / (2 * np.pi)


def solve(f_mhz, a, fc, fs, tree=None):
    """Whole-sample shifts and quantized taps that make every channel match channel 0.

    a[i, t] is channel i's complex amplitude at tone t, and tree[i, t] what the splitter did on the
    way there. Returns (shifts, taps): shifts[i] is 0 or more, taps[i] is a pair of integer arrays.
    """
    chan = np.asarray(a) / (1 if tree is None else np.asarray(tree))
    fits = [describe(f_mhz, chan[i] / chan[0], fc) for i in range(len(chan))]
    late = np.array([delay * fs for *_, delay in fits])              # samples behind channel 0
    whole = np.rint(late).astype(int)
    shifts = whole.max() - whole                                     # hold the early ones back
    taps = []
    for (gain_db, slope_db, phase, _), part in zip(fits, late - whole):
        def want(nu, g=gain_db, s=slope_db, p=phase, d=part):
            # the inverse of the channel. nu is baseband frequency in cycles per sample
            return 10 ** (-(g + s * nu * fs) / 20) * np.exp(-1j * np.radians(p) + 2j * np.pi * nu * d)
        taps.append(fd.quantize(fd.fit_taps(want, NT, BAND)))
    return shifts, taps


def next_interval(last_s, moved_deg, limit_deg, shortest=60.0, longest=1800.0):
    """Seconds until the next calibration, from how far the worst channel moved since the last one.

    Aim for half the limit. Phase has moved moved_deg in last_s, so at that rate half the limit takes
    last_s * (limit_deg / 2) / moved_deg. Never more than double the last interval, and stay between
    the shortest and the longest.
    """
    steady = last_s * (limit_deg / 2) / max(moved_deg, 1e-9)
    return float(np.clip(min(steady, 2 * last_s), shortest, longest))
