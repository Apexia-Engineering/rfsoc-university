# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Synthetic broadcast FM at complex baseband: one wanted station, two neighbours and noise.

Nothing here is recorded off the air. Every signal is made from the formulas in
ITU-R BS.450, so you know exactly what the receiver should find.
"""
from __future__ import annotations

import numpy as np

FS = 1_920_000          # input sample rate, complex samples per second
STATION_HZ = 250_000    # the wanted station sits this far above the centre of the band
DEVIATION = 75_000      # Hz of frequency shift at full modulation
TAU = 75e-6             # pre-emphasis time constant in the Americas and South Korea; 50e-6 in most other places
PILOT_HZ = 19_000

# (frequency in Hz, amplitude) for the left and right audio channels
LEFT = [(1000.0, 0.40)]
RIGHT = [(2500.0, 0.30)]


def _tones(t: np.ndarray, tones, tau: float) -> np.ndarray:
    """A sum of sines after pre-emphasis, which boosts each one by 1 + j w tau."""
    out = np.zeros(len(t))
    for hz, amp in tones:
        g = 1 + 2j * np.pi * hz * tau
        out += amp * abs(g) * np.sin(2 * np.pi * hz * t + np.angle(g))
    return out


def station(t: np.ndarray, left, right, tau: float = TAU) -> np.ndarray:
    """One FM stereo station at 0 Hz with unit amplitude."""
    lt, rt = _tones(t, left, tau), _tones(t, right, tau)
    pilot = 2 * np.pi * PILOT_HZ * t
    mpx = 0.9 * ((lt + rt) / 2 + (lt - rt) / 2 * np.sin(2 * pilot)) + 0.1 * np.sin(pilot)
    assert np.abs(mpx).max() <= 1.0, "the program would over-deviate the station"
    return np.exp(2j * np.pi * DEVIATION * np.cumsum(mpx) / FS)


def make(seconds: float, seed: int = 9, left=None, right=None) -> tuple[np.ndarray, np.ndarray]:
    """Return I and Q as 16-bit integers."""
    n = int(round(seconds * FS))
    t = np.arange(n) / FS
    rng = np.random.default_rng(seed)
    wanted = 0.15 * station(t, left or LEFT, right or RIGHT) * np.exp(2j * np.pi * STATION_HZ * t)
    upper = 0.30 * station(t, [(700.0, 0.4)], [(700.0, 0.4)]) * np.exp(2j * np.pi * (STATION_HZ + 400_000) * t)
    lower = 0.30 * station(t, [(440.0, 0.5)], [(1700.0, 0.2)]) * np.exp(2j * np.pi * (STATION_HZ - 600_000) * t)
    noise = 0.005 * (rng.standard_normal(n) + 1j * rng.standard_normal(n))
    z = wanted + upper + lower + noise

    def fixed(v: np.ndarray) -> np.ndarray:
        return np.clip(np.floor(v * 2**15 + 0.5), -(2**15), 2**15 - 1).astype(np.int64)

    return fixed(z.real), fixed(z.imag)
