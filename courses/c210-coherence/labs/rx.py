# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""rx: a simulated multichannel receiver that every 210 lab measures, aligns and breaks.

The plan is the same on every page of the course:

    ADC            4915.2 MSPS, first Nyquist zone
    NCO            2000 MHz, decimate by 8
    samples        complex, 614.4 MSPS, usable band 2000 +-245.76 MHz
    band we align  1800 to 2200 MHz

Each channel has a gain, a tilt across the band, a delay and a constant phase, and each of those
can move with temperature. The signal that reaches channel i at RF frequency f is multiplied by

    H_i(f) = g_i(f) * exp(-j 2 pi f tau_i) * exp(j phi_i)

Frequencies are in MHz, delays in ps, phases in degrees. 1 ps at 1 GHz is 0.36 degrees.
All randomness is seeded. Nothing here is measured: the sizes of the errors are choices, listed in
Receiver.__init__, and you should replace them with your own numbers once you have some.
"""
from __future__ import annotations

import numpy as np

FS_ADC = 4915.2        # MSPS
DECIM = 8
FS = FS_ADC / DECIM    # 614.4 MSPS, complex
FC = 2000.0            # MHz, the NCO
BAND = (1800.0, 2200.0)

# Noise of one RF-ADC after the decimation filter, for a full scale of |x| = 1.
# AMD DS926 gives -154 dBFS/Hz for an idle dual tile; over 614.4 MHz that is -66.1 dBFS.
# All levels here are meant at the ADC's input. In the complex samples of a real chip, tone and noise
# both read 6.02 dB lower (half of a real tone goes to the negative frequencies), so the ratio of the
# two, which is all that phase errors depend on, is the same.
NOISE_DBFS = -154.0 + 10 * np.log10(FS * 1e6)

# Delay that differs between two channels from one capture to the next and comes from neither
# noise nor drift. Two ADCs of a ZCU208 fed with one 3 GHz signal: 10 fs (arXiv:2611.10476).
SCATTER_FS = 10.0


def wrap(deg):
    """Any angle in degrees, brought into -180 (excluded) to +180 (included)."""
    return 180.0 - np.mod(180.0 - np.asarray(deg, dtype=float), 360.0)


def phase(z):
    """Angle of complex values in degrees."""
    return np.degrees(np.angle(z))


def db(ratio):
    """Amplitude ratio to dB."""
    return 20 * np.log10(np.abs(ratio))


def delay_phase(f_mhz, delay_ps):
    """Phase in degrees that a delay adds at f: minus 360 times the number of cycles it holds."""
    return -360.0 * np.asarray(f_mhz) * np.asarray(delay_ps) * 1e-6


def bins(f_mhz, n: int):
    """The nearest FFT bin of an n-sample capture for each RF frequency, and its true frequency."""
    k = np.rint((np.asarray(f_mhz, dtype=float) - FC) * n / FS).astype(int)
    return k, FC + k * FS / n


def comb(f_mhz, n: int, level_dbfs: float = -12.0, seed: int = 0):
    """Complex samples holding one tone per frequency, each moved to its nearest bin.

    The start phases are random (but seeded), which keeps the peaks of the sum low.
    `level_dbfs` is the level of each tone.
    """
    k, f = bins(np.atleast_1d(f_mhz), n)
    rng = np.random.default_rng(seed)
    start = rng.uniform(0, 2 * np.pi, len(k))
    t = np.arange(n)
    x = np.exp(1j * (2 * np.pi * np.outer(k, t) / n + start[:, None])).sum(axis=0)
    return 10 ** (level_dbfs / 20) * x, f


class Receiver:
    """N channels behind one signal. Deterministic for a given seed."""

    def __init__(self, n: int = 8, seed: int = 1, gain_db: float = 0.4, tilt_db: float = 0.5,
                 delay_ps: float = 60.0, phase_deg: float = 180.0,
                 tc_phase: float = 0.5, tc_spread: float = 0.1, tc_gain: float = -0.02,
                 noise_dbfs: float = NOISE_DBFS, scatter_fs: float = SCATTER_FS):
        rng = np.random.default_rng(seed)
        self.n = n
        self.gain_db = rng.normal(0, gain_db, n)            # dB at the band centre
        self.tilt_db = rng.normal(0, tilt_db, n)            # dB from one band edge to the other
        self.delay_ps = rng.uniform(-delay_ps, delay_ps, n)
        self.phase_deg = rng.uniform(-phase_deg, phase_deg, n)
        # Each channel's phase moves tc_phase degrees per deg C, give or take tc_spread.
        # It moves as a delay would, so the phase at FC and the slope across the band go together.
        self.tc_delay = -rng.normal(tc_phase, tc_spread, n) / (360.0 * FC * 1e-6)     # ps per deg C
        self.tc_gain = rng.normal(tc_gain, abs(tc_gain) / 4, n)                       # dB per deg C
        self.noise_dbfs = noise_dbfs
        self.scatter_fs = scatter_fs
        self.rng = np.random.default_rng(seed + 1000)

    def response(self, f_mhz, rise=0.0):
        """H_i(f), shape (channels, frequencies). `rise` is deg C above the start, per channel or one."""
        f = np.atleast_1d(np.asarray(f_mhz, dtype=float))
        rise = np.broadcast_to(np.asarray(rise, dtype=float), (self.n,))
        gain = self.gain_db + self.tc_gain * rise
        level = gain[:, None] + self.tilt_db[:, None] * (f - FC) / (BAND[1] - BAND[0])
        delay = self.delay_ps + self.tc_delay * rise
        angle = delay_phase(f[None, :], delay[:, None]) + self.phase_deg[:, None]
        return 10 ** (level / 20) * np.exp(1j * np.radians(angle))

    def capture(self, x, rise=0.0, extra=None):
        """One simultaneous capture of all channels: complex array (channels, samples).

        `x` is one period of the signal at the splitter's input. `extra` multiplies the response,
        for example with the errors of a splitter tree: shape (channels, samples) or (channels, 1).
        """
        x = np.asarray(x)
        n = x.shape[-1]
        f = FC + np.fft.fftfreq(n, 1 / FS)
        h = self.response(f, rise)
        scatter = self.rng.normal(0, self.scatter_fs * 1e-3, self.n)
        h = h * np.exp(1j * np.radians(delay_phase(f[None, :], scatter[:, None])))
        if extra is not None:
            h = h * extra
        y = np.fft.ifft(np.fft.fft(x) * h, axis=-1)
        sigma = 10 ** (self.noise_dbfs / 20) / np.sqrt(2)
        return y + sigma * (self.rng.normal(size=y.shape) + 1j * self.rng.normal(size=y.shape))


def tones(y, f_mhz):
    """Complex amplitude of each tone in each channel: shape (channels, tones). Tones sit on bins."""
    n = y.shape[-1]
    k, _ = bins(f_mhz, n)
    return np.fft.fft(y, axis=-1)[..., k] / n


def combining_loss_db(w):
    """How far the sum of complex gains `w` falls short of adding in phase, in dB (0 is perfect)."""
    w = np.asarray(w)
    return -db(np.abs(w.sum(axis=0)) / np.abs(w).sum(axis=0))


def warm_up(t_s, rise=25.0, tau_s=600.0):
    """Temperature rise after power-on: a first-order approach to `rise` with time constant tau."""
    return rise * (1 - np.exp(-np.asarray(t_s, dtype=float) / tau_s))
