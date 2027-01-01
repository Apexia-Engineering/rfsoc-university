# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Five short functions that say how well a radio telescope can do, and how long to average.

Replace each `raise NotImplementedError`. Then run `make test`.
"""
import numpy as np

K_B = 1.380649e-23            # J/K
JY = 1e-26                    # W / m^2 / Hz


def rms_kelvin(tsys, bandwidth_hz, seconds):
    """Radiometer equation: scatter of a total power reading, in kelvin."""
    raise NotImplementedError


def sefd_jy(tsys, effective_area_m2):
    """System equivalent flux density: the source that doubles the receiver's power, in jansky."""
    raise NotImplementedError


def rms_with_gain(tsys, bandwidth_hz, seconds, gain_scatter):
    """The same scatter when the gain also wanders by gain_scatter (a fraction, rms)."""
    raise NotImplementedError


def allan_deviation(x, m):
    """Average x in blocks of m, then take the rms difference of neighbouring blocks over sqrt(2)."""
    raise NotImplementedError


def on_off_kelvin(on, off, tsys):
    """Source temperature from the mean powers on the source and on a reference, (on - off) / off."""
    raise NotImplementedError
