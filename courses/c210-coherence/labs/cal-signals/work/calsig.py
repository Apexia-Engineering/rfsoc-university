# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Estimators for calibration signals. Complete the lines marked with dots.

`ratio` is always channel i's complex amplitude divided by the reference channel's.
"""
from __future__ import annotations

import numpy as np


def widest_delay_ps(spacing_mhz):
    """Largest delay difference, plus or minus, that tones this far apart can measure without doubt."""
    ...  # the phase from one tone to the next must stay within half a turn
    return 0.0


def comb_fit(f_mhz, ratio, f_ref):
    """Delay (ps) and phase at f_ref (deg) from the ratios at the tones of a comb."""
    ...  # as fit_phase in module 1, but starting from complex ratios
    return 0.0, 0.0


def noise_fit(y_ref, y, fs, band, segments=16):
    """Delay (ps) and phase at the band centre (deg) between two channels fed with the same noise.

    Cut both records into segments, average the cross spectrum over them, keep |f| <= band, and fit
    a line to its phase. Delays must be well below one segment.
    """
    ...  # cross spectrum: mean over segments of fft(y) * conj(fft(y_ref)); then comb_fit
    return 0.0, 0.0


def pilot_gain(y, pilot):
    """Complex gain of a known pilot hidden in y: correlate, and divide by the pilot's energy."""
    ...  # np.vdot(a, b) conjugates a
    return 0j


def pilot_samples(pilot_below_db, sigma_deg):
    """Samples needed to read a pilot's phase to sigma_deg, when everything else is that much stronger."""
    ...  # solve sigma = 1 / sqrt(2 SNR N) for N
    return 0.0


def split_tree(first, second):
    """Separate splitter and channels from two measurements.

    first[i]:  channel i on splitter cable i.       first[i]  = k1 * chan[i] * tree[i]
    second[i]: channel i on splitter cable i + 1.   second[i] = k2 * chan[i] * tree[i + 1]
    (the last channel gets cable 0). k1 and k2 are unknown: the source's phase and level at each
    capture. Returns (chan, tree), each relative to its element 0.
    """
    ...  # second / first leaves only the tree, and around the whole loop the tree cancels
    first = np.asarray(first)
    return first / first[0], np.ones(len(first), dtype=complex)
