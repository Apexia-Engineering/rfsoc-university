# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Two-port building blocks for the 250 labs: lines, filters, pads and how to join them.

Everything is a chain (ABCD) matrix, because chains multiply. to_s() turns the product into the
S-parameters an instrument would show. The .sNp files in the labs were made with this module, so
they are synthetic: physics, but not a measurement of any product. Needs NumPy.
"""
from __future__ import annotations

import numpy as np

C0 = 299_792_458.0


def chain(*blocks):
    """Multiply ABCD blocks, first one nearest port 1. Each has shape (points, 2, 2)."""
    out = blocks[0]
    for b in blocks[1:]:
        out = out @ b
    return out


def _stack(a, b, c, d):
    a, b, c, d = np.broadcast_arrays(a, b, c, d)
    return np.stack([np.stack([a, b], -1), np.stack([c, d], -1)], -2).astype(complex)


def series(z):
    return _stack(1, np.asarray(z, complex), 0, 1)


def shunt(y):
    return _stack(1, 0, np.asarray(y, complex), 1)


def line(f, z0, length_m, eps_eff=1.0, loss_db_per_m_at_1ghz=0.0, loss_exponent=0.5):
    """A transmission line. Loss grows as f**loss_exponent: 0.5 is skin effect, 1 is dielectric."""
    f = np.asarray(f, float)
    alpha = loss_db_per_m_at_1ghz * (f / 1e9) ** loss_exponent / 8.685889638
    gl = (alpha + 2j * np.pi * f * np.sqrt(eps_eff) / C0) * length_m
    return _stack(np.cosh(gl), z0 * np.sinh(gl), np.sinh(gl) / z0, np.cosh(gl))


def pad(f, loss_db, z0=50.0):
    """A matched resistive attenuator, built as a T."""
    k = 10 ** (loss_db / 20)
    r1, r2 = z0 * (k - 1) / (k + 1), 2 * z0 * k / (k * k - 1)
    one = np.ones_like(np.asarray(f, float))
    return chain(series(r1 * one), shunt(one / r2), series(r1 * one))


def bandpass(f, f1, f2, order=3, ripple_db=0.1, z0=50.0, q=150.0):
    """A Chebyshev LC band-pass filter with lossy resonators (q is their unloaded Q)."""
    beta = np.log(1 / np.tanh(ripple_db / 17.37))
    gamma = np.sinh(beta / (2 * order))
    a = [np.sin((2 * k - 1) * np.pi / (2 * order)) for k in range(1, order + 1)]
    b = [gamma ** 2 + np.sin(k * np.pi / order) ** 2 for k in range(1, order + 1)]
    g = [2 * a[0] / gamma]
    for k in range(1, order):
        g.append(4 * a[k - 1] * a[k] / (b[k - 1] * g[k - 1]))
    f = np.asarray(f, float)
    fc = np.sqrt(f1 * f2)
    fbw = (f2 - f1) / fc
    x = f / fc - fc / f
    blocks = []
    for k, gk in enumerate(g):
        x_slope = gk / fbw
        arm = x_slope * (1 / q + 1j * x)
        blocks.append(series(z0 * arm) if k % 2 == 0 else shunt(arm / z0))
    return chain(*blocks)


def to_s(m, z0=50.0):
    a, b, c, d = m[:, 0, 0], m[:, 0, 1], m[:, 1, 0], m[:, 1, 1]
    den = a + b / z0 + c * z0 + d
    s = np.empty_like(m)
    s[:, 0, 0] = (a + b / z0 - c * z0 - d) / den
    s[:, 0, 1] = 2 * (a * d - b * c) / den
    s[:, 1, 0] = 2 / den
    s[:, 1, 1] = (-a + b / z0 - c * z0 + d) / den
    return s
