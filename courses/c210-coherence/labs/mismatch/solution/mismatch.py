# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Five small functions that the rest of the course leans on. Reference answer."""
from __future__ import annotations

import numpy as np


def delay_phase(f_mhz, delay_ps):
    """Phase in degrees that a delay adds at f_mhz. A delay makes the phase more negative."""
    return -360.0 * np.asarray(f_mhz, dtype=float) * delay_ps * 1e-6


def fit_phase(f_mhz, phase_deg, f_ref):
    """Split measured phases into a delay and a constant.

    Returns (delay_ps, phase_at_f_ref_deg, rms_residual_deg). `phase_deg` may be wrapped: unwrap it
    first, and fit a straight line by least squares. The line's slope is the delay.
    """
    f = np.asarray(f_mhz, dtype=float)
    p = np.degrees(np.unwrap(np.radians(np.asarray(phase_deg, dtype=float))))
    slope, at_ref = np.polyfit(f - f_ref, p, 1)
    residual = p - (slope * (f - f_ref) + at_ref)
    return -slope / 360.0 * 1e6, at_ref, float(np.sqrt(np.mean(residual**2)))


def combining_loss_db(phase_deg, gain_db=0.0):
    """Loss in dB when channels with these phase and gain errors are added. 0 is perfect."""
    a = 10 ** (np.broadcast_to(gain_db, np.shape(phase_deg)) / 20)
    w = a * np.exp(1j * np.radians(phase_deg))
    return float(-20 * np.log10(np.abs(w.sum()) / a.sum()))


def expected_loss_db(rms_deg, n):
    """Mean power lost when n channels have random (Gaussian) phase errors of rms_deg."""
    s2 = np.radians(rms_deg) ** 2
    return float(-10 * np.log10(np.exp(-s2) + (1 - np.exp(-s2)) / n))


def residual_db(phase_deg, gain_db=0.0):
    """What is left when one channel is subtracted from another, relative to one channel, in dB."""
    g = 10 ** (gain_db / 20) * np.exp(1j * np.radians(phase_deg))
    return float(20 * np.log10(np.abs(1 - g)))
