# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Five small functions that the rest of the course leans on. Complete the lines marked with dots."""
from __future__ import annotations

import numpy as np


def delay_phase(f_mhz, delay_ps):
    """Phase in degrees that a delay adds at f_mhz. A delay makes the phase more negative."""
    ...  # MHz times ps is 1e-6 of a cycle
    return np.zeros_like(np.asarray(f_mhz, dtype=float))


def fit_phase(f_mhz, phase_deg, f_ref):
    """Split measured phases into a delay and a constant.

    Returns (delay_ps, phase_at_f_ref_deg, rms_residual_deg). `phase_deg` may be wrapped: unwrap it
    first, and fit a straight line by least squares. The line's slope is the delay.
    """
    f = np.asarray(f_mhz, dtype=float)
    p = np.asarray(phase_deg, dtype=float)
    ...  # np.unwrap works in radians; np.polyfit(x, y, 1) returns slope, then value at x = 0
    return 0.0, float(p.mean()), float((p * 0 + f * 0).sum())


def combining_loss_db(phase_deg, gain_db=0.0):
    """Loss in dB when channels with these phase and gain errors are added. 0 is perfect."""
    ...  # compare the length of the sum of the arrows with the sum of their lengths
    return 0.0


def expected_loss_db(rms_deg, n):
    """Mean power lost when n channels have random (Gaussian) phase errors of rms_deg."""
    ...  # the lesson derives it: exp(-s2) + (1 - exp(-s2)) / n, with s2 in radians squared
    return 0.0


def residual_db(phase_deg, gain_db=0.0):
    """What is left when one channel is subtracted from another, relative to one channel, in dB."""
    ...  # |1 - g|, where g is the second channel's complex gain relative to the first
    return 0.0
