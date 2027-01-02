# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The standard qubit experiments, written straight for the simulated bench, without QICK.

Module 5 writes the same experiments as QICK programs. These exist so that the judging exercises run anywhere,
and so that the two can be compared.
"""
from __future__ import annotations

import numpy as np

from .chip import F_DECIMATED, Bench, Pulse, Qubit, Shot, Window, gaussian

SIGMA, LENGTH = 0.02, 0.08       # us, the qubit pulse
READ, READ_GAIN = 2.5, 0.1       # us, and fraction of full scale


def shot(q: Qubit, gain: float = 0.0, wait: float = 0.01, relax: float = 300.0, df: float = 0.0,
         read_gain: float = READ_GAIN, read: float = READ) -> Shot:
    """Idle, a Gaussian pulse of this gain on the qubit, a wait, a readout, and `relax` us of nothing."""
    f_read = q.f_r + q.chi2 / 2
    start = LENGTH + wait
    drive = Pulse(q.qubit_ch, 0.0, q.f_q + df, gaussian(SIGMA, LENGTH, gain / 2), 0.002)   # envelope x sine keeps half
    probe = Pulse(0, start, f_read, np.array([read_gain], complex), read)
    n = int(round(read * F_DECIMATED))
    return Shot((drive, probe), (Window(0, start + q.delay, n, f_read),), start + q.delay + read + relax)


def points(bench: Bench, shots: list[Shot], reps: int) -> np.ndarray:
    """Mean I + jQ for each entry of `shots`, normalised to the window length, as QICK's acquire() returns it."""
    raw = bench.run(shots, reps)[0][:, 0] @ [1, 1j]
    return raw.reshape(reps, len(shots)).mean(0) / shots[0].windows[0].n


def singles(bench: Bench, one: Shot, reps: int) -> np.ndarray:
    return bench.run([one], reps)[0][:, 0] @ [1, 1j] / one.windows[0].n


def pi_gain(q: Qubit) -> float:
    """What the Rabi experiment should find: half a turn."""
    return 1 / float(2 * q.rabi * gaussian(SIGMA, LENGTH, 0.5).real.sum() * 0.002)
