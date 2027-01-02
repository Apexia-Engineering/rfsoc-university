# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The pieces of a two-element FX correlator.

Sign convention: the visibility is <X1 x conj(X2)>. If the signal reaches input 2 later by tau, its
phase is +2 pi f tau, with f the frequency on the sky.

Replace each `raise NotImplementedError`. f_engine and fit_delay are done for you. Run `make test`.
"""
import numpy as np

C = 299792458.0                                          # m/s


def geometric_delay(baseline_m, dec_deg, ha_deg):
    """Seconds by which a source reaches antenna 2 later, for antenna 2 `baseline_m` due east of 1.

    A source west of the meridian (positive hour angle) reaches the western antenna first.
    """
    raise NotImplementedError


def f_engine(x, n):
    """Cut x into frames of n samples and transform each one. Shape (frames, n), frequency in order."""
    frames = len(x) // n
    return np.fft.fftshift(np.fft.fft(x[: frames * n].reshape(frames, n), axis=1), axes=1)


def visibility(a, b):
    """Average of a x conj(b) over frames, one complex number for each channel."""
    raise NotImplementedError


def coefficient(v12, p1, p2):
    """Correlation coefficient: the visibility divided by the geometric mean of the two powers."""
    raise NotImplementedError


def stop(v, f_sky_hz, tau):
    """Take a known delay out of a visibility: turn each channel back by 2 pi f tau."""
    raise NotImplementedError


def fit_delay(v, f_hz):
    """(delay in seconds, phase in radians at the middle of the band) of a visibility.

    The phase of v is a straight line against frequency. Try every delay that the channel spacing
    allows, take the one that adds the channels up best, then refine it with a line through what is left.
    The outer tenth on each side is left out: there the filters fall and the other edge folds in.
    """
    df, mid = f_hz[1] - f_hz[0], f_hz.mean()
    edge = len(v) // 10
    v, f_hz = v[edge: len(v) - edge], f_hz[edge: len(v) - edge]
    grid = np.arange(-0.5, 0.5, 1 / (16 * len(v))) / df
    sums = np.abs(np.exp(-2j * np.pi * np.outer(grid, f_hz - mid)) @ v)
    tau = grid[np.argmax(sums)]
    for _ in range(2):
        rest = v * np.exp(-2j * np.pi * (f_hz - mid) * tau)
        angle = np.angle(rest * np.conj(rest.sum()))
        w = np.abs(v)
        tau += np.sum(w * angle * (f_hz - mid)) / np.sum(w * (f_hz - mid) ** 2) / (2 * np.pi)
    return tau, np.angle(np.sum(v * np.exp(-2j * np.pi * (f_hz - mid) * tau)))


def closure_phase(v12, v23, v31):
    """Sum of the three phases around a triangle, in radians. Errors of single antennas cancel."""
    raise NotImplementedError
