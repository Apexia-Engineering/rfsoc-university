# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The heart of a spectrometer: filter bank, accumulator, calibration and a velocity axis.

Replace each `raise NotImplementedError`. Then run `make test`.
"""
import numpy as np

F_HI = 1420.405751768         # MHz, the hydrogen line at rest
C_KMS = 299792.458            # km/s


def prototype(n, taps):
    """The CASPER prototype filter: a sinc one channel wide times a Hamming window, n * taps long."""
    raise NotImplementedError


def accumulate(x, w, n):
    """(sum of |X|^2 over all whole frames, number of frames) for an n-channel filter bank.

    Frame k weights the samples from k * n on with w, folds them to n sums and transforms them.
    Channels come out in frequency order: -fs/2 first, 0 in the middle.
    """
    raise NotImplementedError


def sky_frequency(n, fs_mhz, lo_mhz):
    """Centre frequency of every channel, in MHz, for complex samples mixed down by lo."""
    raise NotImplementedError


def velocity_kms(f_mhz):
    """Radio convention: a source that recedes has a lower frequency and a positive velocity."""
    raise NotImplementedError


def calibrate(on, off, tsys):
    """Antenna temperature in kelvin from two mean spectra. The receiver's shape divides out."""
    raise NotImplementedError
