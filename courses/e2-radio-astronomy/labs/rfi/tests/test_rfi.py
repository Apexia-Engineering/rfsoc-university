# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks on rfi.py: exact cases, then false alarms and bias measured on simulated noise."""
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB), str(LAB.parent)]
import e2lab  # noqa: E402
import survey  # noqa: E402

r = e2lab.load(__file__, "rfi")


def sk_of(p):
    return r.spectral_kurtosis(p.sum(axis=0), (p ** 2).sum(axis=0), len(p))


def test_exact_cases():
    assert sk_of(np.full(100, 7.0)) == pytest.approx(0), "constant power has no scatter at all"
    one = np.zeros(100)
    one[3] = 5.0
    assert sk_of(one) == pytest.approx(101), "everything in one of M frames gives M + 1"
    half = np.tile([0.0, 2.0], 50)
    assert sk_of(half) == pytest.approx(101 / 99), "on half the time looks like noise"


def test_clean_noise_reads_one_at_any_level():
    rng = np.random.default_rng(1)
    p = rng.standard_exponential((1024, 2000)) * np.geomspace(1e-3, 1e3, 2000)
    sk = sk_of(p)
    assert sk.mean() == pytest.approx(1, abs=0.005)
    assert sk.std() == pytest.approx(r.sk_sigma(1024), rel=0.05)
    assert r.sk_sigma(1024) == pytest.approx(0.0624, abs=1e-4)
    assert r.sk_sigma(1_000_000) == pytest.approx(2 / 1000, rel=1e-3)


def test_false_alarms_are_what_was_asked_for():
    rng = np.random.default_rng(2)
    sk = survey.clean_sk(r, rng, 256, 300_000)
    lo, hi = r.sk_limits(256)
    assert np.mean(sk > hi) == pytest.approx(0.00135, abs=0.0003)
    assert np.mean(sk < lo) == pytest.approx(0.00105, abs=0.0003)
    assert hi - 1 > 1 - lo, "the distribution leans to the right"


@pytest.mark.parametrize("channel", list(survey.INTERFERENCE))
def test_interference_moves_it_as_predicted(channel):
    rng = np.random.default_rng(channel)
    name, share, power = survey.INTERFERENCE[channel]
    s1, s2 = survey.dumps(rng, channels=1, count=150, interference={0: (name, share, power)})
    got = r.spectral_kurtosis(s1, s2, survey.M).mean()
    want = survey.expected_sk(share, power)
    assert got == pytest.approx(want, abs=0.05 if want < 2 else 0.3)


def test_average_uses_only_the_good_dumps():
    p = np.array([[1.0, 5.0, 2.0], [3.0, 1.0, 2.0]])
    good = np.array([[True, False, False], [True, True, False]])
    mean, kept = r.average(p, good)
    assert mean[:2] == pytest.approx([2, 1]), "divide by the number of good dumps, not by all of them"
    assert np.isnan(mean[2]) and kept == pytest.approx([1, 0.5, 0])


def test_flagging_on_kurtosis_is_unbiased_and_on_power_is_not():
    rng = np.random.default_rng(3)
    s1, s2 = survey.dumps(rng, channels=400, count=100, m=256)
    p, sk = s1 / 256, r.spectral_kurtosis(s1, s2, 256)
    worst = np.abs(sk - 1) < np.quantile(np.abs(sk - 1), 0.6)
    assert r.average(p, worst)[0].mean() == pytest.approx(1, abs=0.0025)
    assert r.average(p, p < np.quantile(p, 0.6))[0].mean() == pytest.approx(1 - 0.644 / 16, abs=0.004)
