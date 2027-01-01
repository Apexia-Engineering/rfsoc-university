# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""How good a phase measurement can be, and how long it stays good. Reference answer."""
from __future__ import annotations

import numpy as np


def sigma_deg(snr_db, n):
    """Phase scatter of a tone in n complex samples with this SNR per sample, in degrees rms."""
    return np.degrees(1 / np.sqrt(2 * 10 ** (snr_db / 10) * n))


def pair_sigma_deg(snr_db, n):
    """Scatter of the phase difference between two channels whose noise is independent."""
    return np.sqrt(2) * sigma_deg(snr_db, n)


def samples_for(snr_db, target_deg):
    """Complex samples needed for a phase difference with this scatter."""
    return 1 / (10 ** (snr_db / 10) * np.radians(target_deg) ** 2)


def coherence(a, b, segments):
    """Magnitude-squared coherence of two complex records, per FFT bin.

    Cut both into segments, transform each, and compare the averaged cross spectrum with the two
    averaged power spectra. 1 means one is a filtered copy of the other. With one segment the
    answer is 1 for anything at all.
    """
    n = len(a) // segments
    fa = np.fft.fft(np.reshape(a[: n * segments], (segments, n)), axis=1)
    fb = np.fft.fft(np.reshape(b[: n * segments], (segments, n)), axis=1)
    cross = np.mean(fb * np.conj(fa), axis=0)
    return np.abs(cross) ** 2 / (np.mean(np.abs(fa) ** 2, axis=0) * np.mean(np.abs(fb) ** 2, axis=0))


def allan_deg(phase_deg, m):
    """Allan deviation of a phase record for averages of m points: how much neighbouring averages differ.

    Average every m points, take the differences between neighbours, and return the square root of
    half their mean square.
    """
    groups = len(phase_deg) // m
    means = np.reshape(phase_deg[: groups * m], (groups, m)).mean(axis=1)
    return float(np.sqrt(0.5 * np.mean(np.diff(means) ** 2)))
