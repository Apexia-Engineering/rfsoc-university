# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""220 modules 1 and 3: the Allan deviation against NIST's own test data, and the judge against shapes."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import clocks as ck  # noqa: E402

# Nine frequency values from NBS Monograph 140, with the answers in NIST SP 1065, tables 29 and 30.
NBS = np.array([892, 809, 823, 798, 671, 644, 883, 903, 677], float)


@pytest.mark.parametrize("m, want", [(1, 91.22945), (2, 85.95287)])
def test_adev_matches_nist(m, want):
    x = np.concatenate([[0], np.cumsum(NBS - NBS.mean())])
    assert ck.adev(x, 1.0, m) == pytest.approx(want, rel=1e-6)


def test_adev_slopes():
    """White PM falls as 1/tau, white FM as 1/sqrt(tau), a random walk in frequency rises as sqrt(tau)."""
    rng = np.random.default_rng(1)
    n = 100000
    pm = rng.standard_normal(n)
    fm = np.cumsum(rng.standard_normal(n))
    rw = np.cumsum(np.cumsum(rng.standard_normal(n)))
    for x, ratio in ((pm, 1 / 16), (fm, 1 / 4), (rw, 4)):
        assert ck.adev(x, 1, 256) / ck.adev(x, 1, 16) == pytest.approx(ratio, rel=0.25)


def test_models_hit_their_numbers():
    rng = np.random.default_rng(2)
    x = ck.oscillator(ck.OCXO, 20000, 1.0, rng)
    assert ck.adev(x, 1, 1) == pytest.approx(5e-12, rel=0.1)
    only_walk = ck.Osc(white_fm=0, random_walk=1e-12)
    assert ck.adev(ck.oscillator(only_walk, 100000, 1.0, rng), 1, 100) == pytest.approx(1e-11, rel=0.15)


def test_one_ppb():
    c = ck.cost(1e-9, 1e9, 4915.2e6)
    assert c["us gained per day"] == pytest.approx(86.4)
    assert c["degrees of phase per second at the RF"] == pytest.approx(360)
    assert c["samples gained per second"] == pytest.approx(4.9152)


def test_gpsdo_is_the_best_of_both():
    rng = np.random.default_rng(3)
    n = 8 * 3600
    free, gps = ck.oscillator(ck.OCXO, n, 1, rng), ck.gps_pps(n, 1, rng)
    lock = ck.discipline(free, gps, 1, 1000)
    assert np.ptp(lock) < 100e-9 < 10e-6 < np.ptp(free)                    # it does not run away
    assert ck.adev(lock, 1, 8) < ck.adev(gps, 1, 8) / 50                   # and it is quiet in the short term
    assert np.std(lock - lock.mean()) > 2e-9                               # but it is nanoseconds, not picoseconds


def shape(kind, rng, n=400):
    t = np.arange(n) * 5.0
    p = 40 + rng.normal(0, 0.4, n)
    if kind == "drift":
        p = p + 0.9 * t                                # 2.5 ppt at 1 GHz
    elif kind == "jump":
        p[250:] -= 45
    elif kind == "wander":
        p = p + 6 * np.sin(2 * np.pi * t / 1400)
    elif kind == "random":
        p = rng.uniform(-180, 180, n)
    return t, (p + 180) % 360 - 180


@pytest.mark.parametrize("kind", ["locked", "drift", "jump", "wander", "random"])
@pytest.mark.parametrize("seed", range(5))
def test_judge(kind, seed):
    got, _ = ck.judge(*shape(kind, np.random.default_rng(seed)), rf_hz=1e9)
    assert got == kind


def test_a_shallow_line_is_still_a_drift():
    """0.03 deg/s for ten minutes: 18 degrees in all, and 0.08 parts per trillion."""
    rng = np.random.default_rng(6)
    t = np.arange(0, 600, 3.0)
    assert ck.judge(t, 10 + 0.03 * t + rng.normal(0, 0.5, t.size), 1e9)[0] == "drift"
    assert ck.judge(t, 10 + rng.normal(0, 0.5, t.size), 1e9)[0] == "locked"


def test_judge_reads_the_rate():
    _, text = ck.judge(*shape("drift", np.random.default_rng(0)), rf_hz=1e9)
    assert "+0.0025 ppb" in text
