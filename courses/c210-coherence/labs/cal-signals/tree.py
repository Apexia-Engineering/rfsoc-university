# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A simulated splitter and its cables: each output has its own delay, phase and loss."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rx  # noqa: E402


class Tree:
    """N outputs. Sizes: 2 deg rms and 0.15 dB rms, the typical row of a real 8-way splitter's data
    sheet (Mini-Circuits ZN8PD-642W-S+, 1.8 to 3.2 GHz), and cables cut to +-1 mm at 4.3 ps/mm."""

    def __init__(self, n=8, seed=11, phase_deg=2.0, amp_db=0.15, cable_mm=1.0, remate_deg=0.0):
        rng = np.random.default_rng(seed)
        self.n = n
        self.phase = rng.normal(0, phase_deg, n)
        self.amp = rng.normal(0, amp_db, n)
        self.delay = rng.uniform(-cable_mm, cable_mm, n) * 4.3
        self.remate_deg = remate_deg                    # random phase each time a connector is re-made
        self.rng = np.random.default_rng(seed + 1)

    def response(self, f_mhz, shift=0):
        """Shape (channels, frequencies). `shift` = 1: every channel takes the next cable."""
        f = np.atleast_1d(np.asarray(f_mhz, dtype=float))
        h = 10 ** (self.amp[:, None] / 20) * np.exp(
            1j * np.radians(self.phase[:, None] + rx.delay_phase(f[None, :], self.delay[:, None])))
        h = np.roll(h, -shift, axis=0)
        remate = self.rng.normal(0, self.remate_deg, self.n) if self.remate_deg else np.zeros(self.n)
        return h * np.exp(1j * np.radians(remate))[:, None]

    def extra(self, n_samples, shift=0):
        """The same, at the FFT frequencies of an n-sample capture: for Receiver.capture(extra=...)."""
        return self.response(rx.FC + np.fft.fftfreq(n_samples, 1 / rx.FS), shift)
