# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks on mismatch.py: cases worked by hand first, then the simulated receiver."""
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB), str(LAB.parent)]
import budget  # noqa: E402
import c210lab  # noqa: E402
import rx  # noqa: E402

m = c210lab.load(__file__, "mismatch")


def test_one_picosecond_at_one_gigahertz():
    assert m.delay_phase(1000.0, 1.0) == pytest.approx(-0.36)


def test_phase_grows_with_frequency():
    got = m.delay_phase(np.array([1000.0, 2000.0, 3500.0]), 10.0)
    assert got == pytest.approx([-3.6, -7.2, -12.6])


def test_fit_finds_a_pure_delay():
    f = np.linspace(1800, 2200, 9)
    delay, at_ref, rms = m.fit_phase(f, rx.wrap(rx.delay_phase(f, 1627.6)), 2000.0)
    assert delay == pytest.approx(1627.6, abs=1e-6)
    assert rx.wrap(at_ref) == pytest.approx(rx.wrap(-360 * 2000 * 1627.6e-6), abs=1e-6)
    assert rms < 1e-6


def test_fit_finds_a_pure_phase():
    f = np.linspace(1800, 2200, 9)
    delay, at_ref, rms = m.fit_phase(f, np.full(9, 41.0), 2000.0)
    assert (delay, at_ref, rms) == pytest.approx((0.0, 41.0, 0.0), abs=1e-9)


def test_fit_on_the_simulated_receiver():
    r = rx.Receiver(8, seed=4)
    x, f = rx.comb(np.linspace(1800, 2200, 9), 4096, level_dbfs=-24)
    a = rx.tones(r.capture(x), f)
    for i in range(1, 8):
        delay, at_ref, _ = m.fit_phase(f, rx.phase(a[i] / a[0]), rx.FC)
        truth = r.delay_ps[i] - r.delay_ps[0]
        assert delay == pytest.approx(truth, abs=0.2)
        h = r.response([rx.FC])[:, 0]
        assert rx.wrap(at_ref - rx.phase(h[i] / h[0])) == pytest.approx(0, abs=0.1)


def test_combining_loss():
    assert m.combining_loss_db(np.zeros(8)) == pytest.approx(0, abs=1e-12)
    assert m.combining_loss_db([0, 180]) > 200                       # two equal channels cancel
    assert m.combining_loss_db([-30, 30]) == pytest.approx(1.2494, abs=1e-3)     # cos 30
    assert m.combining_loss_db([0, 0], [0, 6]) == pytest.approx(0, abs=1e-12)    # gain alone costs nothing here


def test_expected_loss_matches_random_trials():
    rng = np.random.default_rng(3)
    for rms in (5.0, 20.0, 60.0):
        w = np.exp(1j * np.radians(rng.normal(0, rms, (40000, 8))))
        power = np.mean(np.abs(w.mean(axis=1)) ** 2)
        assert m.expected_loss_db(rms, 8) == pytest.approx(-10 * np.log10(power), abs=0.03)


def test_subtraction_is_far_less_forgiving():
    assert m.residual_db(1.0) == pytest.approx(-35.16, abs=0.01)
    assert m.residual_db(0.0, 0.1) == pytest.approx(-38.73, abs=0.01)
    assert m.residual_db(60.0) == pytest.approx(0.0, abs=1e-9)


def test_budget_lines():
    got = {what: deg for what, _, deg in budget.rows(3500, 4915.2, 2, 1000)}
    assert got["2 mm of cable, SUCOFLEX 104"] == pytest.approx(10.84, abs=0.01)
    assert got["MTS, general: 1 sample"] == pytest.approx(256.35, abs=0.01)
    assert got["MTS with a forwarded clock: 10 ps"] == pytest.approx(12.6)
    assert got["8-way splitter, port to port, maximum"] == 12.0
