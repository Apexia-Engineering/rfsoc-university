# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks on radiometer.py: numbers worked by hand, then a simulated receiver."""
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB), str(LAB.parent)]
import e2lab  # noqa: E402
import observe  # noqa: E402

r = e2lab.load(__file__, "radiometer")


def test_radiometer_equation_by_hand():
    assert r.rms_kelvin(50, 1e6, 1) == pytest.approx(0.050)
    assert r.rms_kelvin(50, 4e6, 100) == pytest.approx(0.0025)


def test_radiometer_equation_against_noise():
    """Real noise, squared and averaged: the scatter must come from the formula, not from the model."""
    rng = np.random.default_rng(5)
    n, runs = 400, 4000                                   # 400 independent complex samples = B x t
    x = rng.normal(size=(runs, n)) + 1j * rng.normal(size=(runs, n))
    power = np.mean(np.abs(x) ** 2, axis=1) / 2 * 50.0    # a 50 K system
    assert np.std(power) == pytest.approx(r.rms_kelvin(50, 1e6, n / 1e6), rel=0.04)


def test_sefd():
    # A 3 m dish with 60 % efficiency and a 100 K system.
    area = 0.6 * np.pi * 1.5 ** 2
    assert r.sefd_jy(100, area) == pytest.approx(65_106, rel=1e-3)
    assert r.sefd_jy(100, 2 * area) == pytest.approx(65_106 / 2, rel=1e-3)


def test_gain_scatter_sets_a_floor():
    assert r.rms_with_gain(50, 1e6, 1, 0) == pytest.approx(0.050)
    assert r.rms_with_gain(50, 1e6, 1e9, 1e-3) == pytest.approx(0.050, rel=1e-3)
    assert r.rms_with_gain(50, 1e6, 1, 1e-3) == pytest.approx(0.0707, rel=1e-3)


def test_allan_deviation():
    assert r.allan_deviation(np.array([0.0, 2.0, 0.0, 2.0]), 1) == pytest.approx(np.sqrt(2))
    assert r.allan_deviation(np.array([1.0, 3.0, 1.0, 3.0]), 2) == pytest.approx(0)
    x = np.random.default_rng(2).normal(0, 3, 400_000)
    assert r.allan_deviation(x, 1) == pytest.approx(3, rel=0.01)
    assert r.allan_deviation(x, 100) == pytest.approx(0.3, rel=0.05)
    ramp = 0.01 * np.arange(10_000)                        # drift D per reading gives D m / sqrt(2)
    assert r.allan_deviation(ramp, 100) == pytest.approx(0.01 * 100 / np.sqrt(2), rel=1e-6)


def test_steady_receiver_follows_the_equation():
    x = observe.record(hours=1, walk=0)
    for t in (1, 10, 100):
        assert r.allan_deviation(x, int(t / observe.DT)) == pytest.approx(r.rms_kelvin(50, 1e6, t), rel=0.2)


def test_drifting_receiver_does_not():
    x = observe.record()
    ratio = r.allan_deviation(x, int(1000 / observe.DT)) / r.rms_kelvin(50, 1e6, 1000)
    assert ratio > 20


def test_switching_finds_a_weak_source():
    on, off = observe.switched(0.02)
    assert r.on_off_kelvin(on, off, observe.TSYS) == pytest.approx(0.02, abs=3 * 2 * r.rms_kelvin(50, 1e6, 4 * 3600))
    assert r.on_off_kelvin([51.0], [50.0], 50.0) == pytest.approx(1.0)
