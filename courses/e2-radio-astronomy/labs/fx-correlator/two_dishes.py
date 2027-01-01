# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A simulated array: one point source, antennas on an east-west line, and receivers with faults.

Every antenna sees the same noise from the source at its own time, adds noise of its own, and then
suffers a cable delay, a phase and a gain that the correlator does not know.
"""
import numpy as np

C = 299792458.0
EARTH = 7.2921159e-5                     # rad/s, one turn in a sidereal day


class Array:
    def __init__(self, east_m=(0.0, 150.0), f0=1420e6, fs=20e6, n=64,
                 cable_s=(0.0, 35e-9), phase_deg=(0.0, 70.0), gain=(1.0, 0.8)):
        self.east, self.f0, self.fs, self.n = np.array(east_m), f0, fs, n
        self.cable, self.phase, self.gain = np.array(cable_s), np.radians(phase_deg), np.array(gain)
        self.f = f0 + (np.arange(n) - n // 2) * fs / n          # channel centres on the sky, Hz
        self.band = slice(n // 10, n - n // 10)                 # the channels to trust: not the edges

    def geometry(self, dec, ha):
        """Arrival time at each antenna, in seconds, against the one at east = 0."""
        return self.east / C * np.cos(np.radians(dec)) * np.sin(np.radians(ha))

    def capture(self, dec, ha, source, frames, rng, noise=1.0):
        """Complex samples of every antenna. `source` and `noise` are powers."""
        size = frames * self.n
        white = lambda: (rng.standard_normal(size) + 1j * rng.standard_normal(size)) / np.sqrt(2)   # noqa: E731
        sky = np.fft.fft(np.sqrt(source) * white())
        f = self.f0 + np.fft.fftfreq(size, 1 / self.fs)
        out = []
        for t, c, p, g in zip(self.geometry(dec, ha), self.cable, self.phase, self.gain):
            own = np.fft.fft(np.sqrt(noise) * white())
            # The source arrives late by t. The cable delays the source and the receiver's noise alike.
            total = (sky * np.exp(-2j * np.pi * f * t) + own) * np.exp(-2j * np.pi * (f * c)) * g * np.exp(-1j * p)
            out.append(np.fft.ifft(total))
        return out


def hour_angle(start_deg, seconds):
    return start_deg + np.degrees(EARTH * seconds)
