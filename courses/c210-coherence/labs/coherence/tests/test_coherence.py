# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks on coherence.py: hand-worked numbers, then simulated captures and records."""
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB), str(LAB.parent)]
import c210lab  # noqa: E402
import drift  # noqa: E402

c = c210lab.load(__file__, "coherence")


def two(n, snr_db, seed=0):
    """A common wideband signal seen by two channels, each with its own noise."""
    rng = np.random.default_rng(seed)
    w = lambda: (rng.normal(size=n) + 1j * rng.normal(size=n)) / np.sqrt(2)      # noqa: E731
    s, k = w(), 10 ** (-snr_db / 20)
    return s + k * w(), 0.8 * np.exp(1j) * s + 0.8 * k * w()


def test_noise_limit():
    assert c.sigma_deg(20, 4096) == pytest.approx(0.0633, abs=1e-4)
    assert c.pair_sigma_deg(20, 4096) == pytest.approx(0.0895, abs=1e-4)
    assert c.samples_for(20, 0.0895) == pytest.approx(4096, rel=0.01)


def test_captures_reach_the_limit_and_do_not_beat_it():
    for snr, n in ((10, 256), (30, 512)):
        got = drift.captures(snr, n, 1500, seed=5).std()
        assert got == pytest.approx(c.pair_sigma_deg(snr, n), rel=0.07)


def test_coherence_of_one_segment_is_always_one():
    rng = np.random.default_rng(1)
    a, b = rng.normal(size=(2, 512)) + 0j
    assert c.coherence(a, b, 1) == pytest.approx(1.0)


def test_coherence_measures_snr():
    a, b = two(1 << 17, 10.0)
    got = c.coherence(a, b, 256).mean()
    assert got == pytest.approx((10 / 11) ** 2, abs=0.01)


def test_unrelated_channels_read_one_over_the_number_of_averages():
    rng = np.random.default_rng(2)
    a, b = (rng.normal(size=(2, 1 << 16)) + 1j * rng.normal(size=(2, 1 << 16)))
    for k in (8, 64):
        assert c.coherence(a, b, k).mean() == pytest.approx(1 / k, rel=0.1)


def test_allan_deviation_of_noise_and_of_drift():
    rng = np.random.default_rng(4)
    white = rng.normal(0, 0.1, 100_000)
    assert c.allan_deg(white, 1) == pytest.approx(0.1, rel=0.02)
    assert c.allan_deg(white, 100) == pytest.approx(0.01, rel=0.08)
    ramp = 0.002 * np.arange(10_000)
    assert c.allan_deg(ramp, 50) == pytest.approx(0.002 * 50 / np.sqrt(2))


def test_the_demonstration_record_has_a_best_averaging_time():
    p = drift.record()
    short, best, long = (c.allan_deg(p, m) for m in (1, 30, 500))
    assert best < short / 3.5 and best < long / 3.5
