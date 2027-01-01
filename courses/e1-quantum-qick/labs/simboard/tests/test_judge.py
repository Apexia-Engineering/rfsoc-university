# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The fits recover what was put in, and the judges object to what is wrong and to nothing else."""
from __future__ import annotations

import numpy as np
import pytest
from simboard import judge


def decay(t1: float, span: float, n: int = 41, noise: float = 0.01, seed: int = 1) -> tuple[np.ndarray, np.ndarray]:
    t = np.linspace(0, span, n)
    return t, 0.03 + 0.94 * np.exp(-t / t1) + np.random.default_rng(seed).normal(0, noise, n)


def test_good_decay() -> None:
    for seed in range(5):
        t, y = decay(62, 310, seed=seed)
        d = judge.fit_decay(t, y)
        assert abs(d.t1 - 62) < 4 * d.t1_err and d.t1_err < 3
        assert judge.judge_decay(t, d, (0.97, 0.03)) == []


@pytest.mark.parametrize("t1, span, word", [(400, 60, "sweep"), (62, 100, "floor is a guess"), (2, 400, "between two points")])
def test_bad_sweeps(t1: float, span: float, word: str) -> None:
    t, y = decay(t1, span)
    assert any(word in s for s in judge.judge_decay(t, judge.fit_decay(t, y)))


def test_two_exponentials_are_noticed() -> None:
    t = np.linspace(0, 300, 61)
    y = 0.5 * np.exp(-t / 8) + 0.5 * np.exp(-t / 120) + np.random.default_rng(2).normal(0, 0.004, 61)
    assert any("one exponential" in s for s in judge.judge_decay(t, judge.fit_decay(t, y)))


@pytest.mark.parametrize("pi", [0.18, 0.42, 0.95])
def test_rabi_fit(pi: float) -> None:
    x = np.linspace(0, 1, 41)
    y = 0.03 + 0.94 * np.sin(np.pi * x / 2 / pi) ** 2 + np.random.default_rng(3).normal(0, 0.01, 41)
    r = judge.fit_rabi(x, y)
    assert r.pi == pytest.approx(pi, rel=0.02)
    assert judge.judge_rabi(x, r, (0.03, 0.97)) == []


@pytest.mark.parametrize("scale, word", [(1.3, "impossible"), (0.5, "detuned")])
def test_rabi_contrast(scale: float, word: str) -> None:
    x = np.linspace(0, 1, 41)
    y = 0.03 + scale * 0.94 * np.sin(np.pi * x / 0.84) ** 2
    assert any(word in s for s in judge.judge_rabi(x, judge.fit_rabi(x, y), (0.03, 0.97)))


def clouds(snr: float, eg: float, ge: float, n: int = 20000) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(4)
    a, b = 20 + 5j, 20 + 5j + snr * np.exp(0.7j)
    noise = rng.normal(0, 1, (2, n)) + 1j * rng.normal(0, 1, (2, n))
    g = np.where(rng.random(n) < eg, b, a) + noise[0]
    return g, np.where(rng.random(n) < ge, a, b) + noise[1]


def test_readout_calibration() -> None:
    r = judge.calibrate_readout(*clouds(5.0, 0.03, 0.05))
    assert r.snr == pytest.approx(5.0, abs=0.25)          # the shots that decayed pull both medians inwards a little
    blur = judge.norm.sf(2.5)
    assert r.p_eg == pytest.approx(0.03 + 0.94 * blur, abs=0.005) and r.p_ge == pytest.approx(0.05 + 0.90 * blur, abs=0.006)
    assert judge.judge_readout(r, 20000, 2.5, 62.0, 0.03) == []


def test_too_good_and_too_bad() -> None:
    good = judge.calibrate_readout(*clouds(9.0, 0.0, 0.0))
    assert sum("too good" in s for s in judge.judge_readout(good, 20000, 2.5, 62.0, 0.03)) == 2
    bad = judge.calibrate_readout(*clouds(9.0, 0.2, 0.05))
    assert any("preparation" in s for s in judge.judge_readout(bad, 20000, 2.5, 62.0, 0.03))


def test_median_of_complex_numbers_is_a_trap() -> None:
    g, _ = clouds(5.0, 0.0, 0.0, 2001)
    assert abs(judge.centre(g) - (20 + 5j)) < 0.1
    assert abs(np.median(g[:2001].reshape(3, 667), axis=1).imag - 5).max() > 0.1


def test_floor_adds_up() -> None:
    """Clouds far apart: only the idle population and the decay in the first half of the window remain."""
    eg, ge = judge.floor_errors(100.0, 2.5, 62.0, 0.03)
    assert eg == pytest.approx(0.03) and ge == pytest.approx(0.03 + 2.5 / 124)
