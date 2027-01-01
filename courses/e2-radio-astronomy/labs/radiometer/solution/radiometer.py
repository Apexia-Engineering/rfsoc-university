# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Five short functions that say how well a radio telescope can do, and how long to average."""
import numpy as np

K_B = 1.380649e-23            # J/K
JY = 1e-26                    # W / m^2 / Hz


def rms_kelvin(tsys, bandwidth_hz, seconds):
    """Radiometer equation: scatter of a total power reading, in kelvin."""
    return tsys / np.sqrt(bandwidth_hz * seconds)


def sefd_jy(tsys, effective_area_m2):
    """System equivalent flux density: the source that doubles the receiver's power, in jansky."""
    return 2 * K_B * tsys / effective_area_m2 / JY


def rms_with_gain(tsys, bandwidth_hz, seconds, gain_scatter):
    """The same scatter when the gain also wanders by gain_scatter (a fraction, rms)."""
    return tsys * np.sqrt(1 / (bandwidth_hz * seconds) + gain_scatter ** 2)


def allan_deviation(x, m):
    """Average x in blocks of m, then take the rms difference of neighbouring blocks over sqrt(2)."""
    n = len(x) // m
    blocks = np.reshape(x[:n * m], (n, m)).mean(axis=1)
    return np.sqrt(0.5 * np.mean(np.diff(blocks) ** 2))


def on_off_kelvin(on, off, tsys):
    """Source temperature from the mean powers on the source and on a reference, (on - off) / off."""
    return tsys * (np.mean(on) - np.mean(off)) / np.mean(off)
