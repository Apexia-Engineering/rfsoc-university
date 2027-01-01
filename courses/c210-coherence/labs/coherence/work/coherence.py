# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""How good a phase measurement can be, and how long it stays good. Complete the lines with dots."""
from __future__ import annotations

import numpy as np


def sigma_deg(snr_db, n):
    """Phase scatter of a tone in n complex samples with this SNR per sample, in degrees rms."""
    ...  # 1 / sqrt(2 SNR n) radians, with SNR as a power ratio
    return 0.0


def pair_sigma_deg(snr_db, n):
    """Scatter of the phase difference between two channels whose noise is independent."""
    ...
    return 0.0


def samples_for(snr_db, target_deg):
    """Complex samples needed for a phase difference with this scatter."""
    ...
    return 0.0


def coherence(a, b, segments):
    """Magnitude-squared coherence of two complex records, per FFT bin.

    Cut both into segments, transform each, and compare the averaged cross spectrum with the two
    averaged power spectra. 1 means one is a filtered copy of the other. With one segment the
    answer is 1 for anything at all.
    """
    n = len(a) // segments
    ...  # average first, then square
    return np.ones(n)


def allan_deg(phase_deg, m):
    """Allan deviation of a phase record for averages of m points: how much neighbouring averages differ.

    Average every m points, take the differences between neighbours, and return the square root of
    half their mean square.
    """
    ...
    return float(np.std(phase_deg) / np.sqrt(m))  # the usual guess, right only for white noise
