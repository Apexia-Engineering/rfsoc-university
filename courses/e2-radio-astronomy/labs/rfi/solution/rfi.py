# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Spectral kurtosis: the estimator, its thresholds, and averaging around the flags.

s1 is the sum of M power values of one channel, and s2 is the sum of their squares.
"""
import numpy as np


def spectral_kurtosis(s1, s2, m):
    """1 for Gaussian noise of any level, below 1 for a steady carrier, above 1 for short bursts."""
    return (m + 1) / (m - 1) * (m * s2 / s1 ** 2 - 1)


def sk_sigma(m):
    """Standard deviation of the estimator on clean noise."""
    return np.sqrt(4 * m ** 2 / ((m - 1) * (m + 2) * (m + 3)))


def sk_limits(m, pfa=0.0013499):
    """(low, high): clean noise falls below the first, and above the second, with probability pfa each.

    The distribution leans to the right, so the limits are not at equal distances from 1. This builds a
    Pearson type IV curve from the estimator's first four moments, as Nita and Gary do, and adds it up.
    """
    mu2 = 4 * m ** 2 / ((m - 1) * (m + 2) * (m + 3))
    mu3 = 16 * m ** 3 * (5 * m - 7) / ((m - 1) ** 2 * (m + 2) * (m + 3) * (m + 4) * (m + 5))
    mu4 = (48 * m ** 4 * (m ** 3 + 98 * m ** 2 - 185 * m + 78)
           / ((m - 1) ** 3 * (m + 2) * (m + 3) * (m + 4) * (m + 5) * (m + 6) * (m + 7)))
    b1, b2 = mu3 ** 2 / mu2 ** 3, mu4 / mu2 ** 2
    r = 6 * (b2 - b1 - 1) / (2 * b2 - 3 * b1 - 6)
    root = np.sqrt(16 * (r - 1) - b1 * (r - 2) ** 2)
    nu = -r * (r - 2) * np.sqrt(b1) / root
    width = np.sqrt(mu2) * root / 4
    middle = 1 - (r - 2) * np.sqrt(mu2 * b1) / 4
    x = np.linspace(0, 1 + 40 * np.sqrt(mu2), 400_001)
    u = (x - middle) / width
    log_p = -(r + 2) / 2 * np.log1p(u ** 2) - nu * np.arctan(u)
    share = np.cumsum(np.exp(log_p - log_p.max()))
    return tuple(np.interp([pfa, 1 - pfa], share / share[-1], x))


def average(power, good):
    """(mean over the good dumps, share of the dumps kept) for each channel. NaN where nothing is left."""
    kept = good.sum(axis=0)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(good, power, 0).sum(axis=0) / kept, kept / len(good)
