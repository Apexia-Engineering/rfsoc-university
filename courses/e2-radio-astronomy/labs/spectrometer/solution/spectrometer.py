# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The heart of a spectrometer: filter bank, accumulator, calibration and a velocity axis."""
import numpy as np

F_HI = 1420.405751768         # MHz, the hydrogen line at rest
C_KMS = 299792.458            # km/s


def prototype(n, taps):
    """The CASPER prototype filter: a sinc one channel wide times a Hamming window, n * taps long."""
    i = np.arange(n * taps)
    return np.hamming(n * taps) * np.sinc((i + 0.5) / n - taps / 2)


def accumulate(x, w, n):
    """(sum of |X|^2 over all whole frames, number of frames) for an n-channel filter bank.

    Frame k weights the samples from k * n on with w, folds them to n sums and transforms them.
    Channels come out in frequency order: -fs/2 first, 0 in the middle.
    """
    taps = len(w) // n
    frames = len(x) // n - taps + 1
    blocks = x[: (frames + taps - 1) * n].reshape(-1, n)
    v = sum(blocks[t: t + frames] * w[t * n: (t + 1) * n] for t in range(taps))
    return np.fft.fftshift((np.abs(np.fft.fft(v, axis=1)) ** 2).sum(axis=0)), frames


def sky_frequency(n, fs_mhz, lo_mhz):
    """Centre frequency of every channel, in MHz, for complex samples mixed down by lo."""
    return lo_mhz + (np.arange(n) - n // 2) * fs_mhz / n


def velocity_kms(f_mhz):
    """Radio convention: a source that recedes has a lower frequency and a positive velocity."""
    return C_KMS * (F_HI - f_mhz) / F_HI


def calibrate(on, off, tsys):
    """Antenna temperature in kelvin from two mean spectra. The receiver's shape divides out."""
    return tsys * (on - off) / off
