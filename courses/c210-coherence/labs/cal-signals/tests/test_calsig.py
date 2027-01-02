# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks on calsig.py, each against a simulated receiver whose true errors are known."""
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB), str(LAB.parent)]
import c210lab  # noqa: E402
import compare  # noqa: E402
import rx  # noqa: E402
import tree  # noqa: E402

c = c210lab.load(__file__, "calsig")
compare.c = c


@pytest.fixture
def r():
    return rx.Receiver(8, seed=4)


def test_tone_spacing_limits_the_delay():
    assert c.widest_delay_ps(50.0) == pytest.approx(10000.0)
    f = np.linspace(1800, 2200, 9)                     # 50 MHz apart
    for delay, found in ((9900.0, 9900.0), (10100.0, -9900.0)):
        ratio = np.exp(1j * np.radians(rx.delay_phase(f, delay)))
        assert c.comb_fit(f, ratio, 2000.0)[0] == pytest.approx(found, abs=1e-6)


def test_comb_and_noise_find_delay_and_phase(r):
    for name, d_max, p_max in (("comb of 9", 0.1, 0.05), ("noise", 0.3, 0.05)):
        d, p = compare.errors(name, r, trials=4)
        assert d < d_max and p < p_max, name


def test_pilot_gain_is_unbiased():
    rng = np.random.default_rng(1)
    pilot = rng.choice([-1, 1], 8192) + 0j
    assert c.pilot_gain(0.3j * pilot, pilot) == pytest.approx(0.3j)


def test_pilot_phase_scatter_is_what_the_formula_says():
    """A pilot 20 dB down, read over the number of samples that should give 2 degrees."""
    n = int(c.pilot_samples(20.0, 2.0))
    assert n == 41036 or n == 41035
    n //= 10                                            # a tenth of the samples: sqrt(10) times the error
    rng = np.random.default_rng(2)
    err = []
    for _ in range(300):
        pilot = np.exp(2j * np.pi * rng.random(n))
        other = (rng.normal(size=n) + 1j * rng.normal(size=n)) / np.sqrt(2) * 10
        err.append(np.degrees(np.angle(c.pilot_gain(pilot + other, pilot))))
    assert np.std(err) == pytest.approx(2.0 * np.sqrt(10), rel=0.15)


def test_swap_separates_the_tree_from_the_channels(r):
    t = tree.Tree(8)
    x, f = rx.comb([2000.0], 4096, level_dbfs=-12)
    _, p_true = compare.truth(r)
    # the source's phase between the two captures is unknown; at pi the steps wrap from +180 to -180
    for turn in (*np.linspace(0, 6, 7), np.pi):
        first = rx.tones(r.capture(x, extra=t.extra(4096)), f)[:, 0]
        second = rx.tones(r.capture(x * np.exp(1j * turn), extra=t.extra(4096, shift=1)), f)[:, 0]
        chan, found = c.split_tree(first, second)
        t_true = t.response([2000.0])[:, 0]
        assert np.abs(rx.wrap(rx.phase(chan) - p_true)).max() < 0.1
        assert np.abs(rx.wrap(rx.phase(found) - rx.phase(t_true / t_true[0]))).max() < 0.1
    naive = rx.wrap(rx.phase(first / first[0]) - p_true)
    assert np.abs(naive).max() > 2
