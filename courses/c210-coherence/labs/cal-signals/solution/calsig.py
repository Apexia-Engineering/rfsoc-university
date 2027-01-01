# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Estimators for calibration signals. Reference answer.

`ratio` is always channel i's complex amplitude divided by the reference channel's.
"""
from __future__ import annotations

import numpy as np


def widest_delay_ps(spacing_mhz):
    """Largest delay difference, plus or minus, that tones this far apart can measure without doubt."""
    return 1e6 / (2 * spacing_mhz)


def comb_fit(f_mhz, ratio, f_ref):
    """Delay (ps) and phase at f_ref (deg) from the ratios at the tones of a comb."""
    p = np.unwrap(np.angle(ratio))
    slope, at_ref = np.polyfit(np.asarray(f_mhz) - f_ref, p, 1)
    return -slope / (2 * np.pi) * 1e6, float(np.degrees(at_ref))


def noise_fit(y_ref, y, fs, band, segments=16):
    """Delay (ps) and phase at the band centre (deg) between two channels fed with the same noise.

    Cut both records into segments, average the cross spectrum over them, keep |f| <= band, and fit
    a line to its phase. Delays must be well below one segment.
    """
    n = len(y) // segments
    a = np.fft.fft(np.reshape(y_ref[: n * segments], (segments, n)), axis=1)
    b = np.fft.fft(np.reshape(y[: n * segments], (segments, n)), axis=1)
    cross = np.fft.fftshift(np.mean(b * np.conj(a), axis=0))
    f = np.fft.fftshift(np.fft.fftfreq(n, 1 / fs))
    keep = np.abs(f) <= band
    return comb_fit(f[keep], cross[keep], 0.0)


def pilot_gain(y, pilot):
    """Complex gain of a known pilot hidden in y: correlate, and divide by the pilot's energy."""
    return np.vdot(pilot, y) / np.vdot(pilot, pilot).real


def pilot_samples(pilot_below_db, sigma_deg):
    """Samples needed to read a pilot's phase to sigma_deg, when everything else is that much stronger."""
    return 10 ** (pilot_below_db / 10) / (2 * np.radians(sigma_deg) ** 2)


def split_tree(first, second):
    """Separate splitter and channels from two measurements.

    first[i]:  channel i on splitter cable i.       first[i]  = k1 * chan[i] * tree[i]
    second[i]: channel i on splitter cable i + 1.   second[i] = k2 * chan[i] * tree[i + 1]
    (the last channel gets cable 0). k1 and k2 are unknown: the source's phase and level at each
    capture. Returns (chan, tree), each relative to its element 0.
    """
    step = np.asarray(second) / np.asarray(first)             # k2 / k1 * tree[i + 1] / tree[i]
    # Around the loop the tree ratios multiply to 1, so the geometric mean of the steps is k2 / k1.
    # Take out the mean direction first: otherwise the mean of wrapped angles can be 360/N off.
    lean = step.mean() / np.abs(step.mean())
    log = np.log(np.abs(step)) + 1j * np.angle(step / lean)
    log = log - log.mean()
    tree = np.exp(np.concatenate([[0], np.cumsum(log)[:-1]]))
    chan = np.asarray(first) / tree
    return chan / chan[0], tree
