# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks on correlate.py: signs first, then delays with known answers, then the whole observation."""
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB), str(LAB.parent)]
import e2lab  # noqa: E402
import observe  # noqa: E402
import theory  # noqa: E402
import two_dishes  # noqa: E402

c = e2lab.load(__file__, "correlate")


def pair(tau, n=64, frames=2000, f0=1420e6, fs=20e6, noise=0.0, seed=1):
    """Two inputs with the same noise, the second later by tau."""
    d = two_dishes.Array(east_m=(0, 0), f0=f0, fs=fs, n=n, cable_s=(0, tau), phase_deg=(0, 0), gain=(1, 1))
    return d, d.capture(0, 0, 1.0, frames, np.random.default_rng(seed), noise)


def test_geometric_delay():
    assert c.geometric_delay(299.792458, 0, 90) == pytest.approx(1e-6)
    assert c.geometric_delay(150, 40, 20) == pytest.approx(131.1e-9, abs=0.1e-9)
    assert c.geometric_delay(150, 40, -20) == pytest.approx(-131.1e-9, abs=0.1e-9)
    assert c.geometric_delay(150, 40, 0) == 0


def test_visibility_sign_and_size():
    a = np.array([[1j, 2], [1j, 2]])
    b = np.array([[1, 2j], [1, 2j]])
    assert c.visibility(a, b) == pytest.approx([1j, -4j]), "a x conj(b), averaged over the frames (axis 0)"


def test_coefficient_never_exceeds_one():
    rng = np.random.default_rng(0)
    a = rng.normal(size=(50, 32)) + 1j * rng.normal(size=(50, 32))
    b = 0.9 * a + 0.1 * (rng.normal(size=(50, 32)) + 1j * rng.normal(size=(50, 32)))
    rho = c.coefficient(c.visibility(a, b), c.visibility(a, a).real, c.visibility(b, b).real)
    assert np.all(np.abs(rho) <= 1) and np.all(np.abs(rho) > 0.9)
    scaled = c.coefficient(c.visibility(7 * a, b), c.visibility(7 * a, 7 * a).real, c.visibility(b, b).real)
    assert scaled == pytest.approx(rho), "a gain on one input must not change the coefficient"


@pytest.mark.parametrize("tau", [0.0, 5e-9, -37e-9])
def test_phase_slope_is_the_delay(tau):
    d, (x1, x2) = pair(tau)
    v = c.visibility(c.f_engine(x1, d.n), c.f_engine(x2, d.n))
    assert c.fit_delay(v, d.f)[0] == pytest.approx(tau, abs=0.1e-9)
    left = c.stop(v, d.f, tau)
    assert np.abs(np.angle(left[d.band])).max() < 0.03, "stopping with the true delay must leave no phase at all"


def test_coherence_lost_to_the_frame():
    """The part of the frame that the two inputs do not share is noise. The loss is tau over the frame."""
    d, (x1, x2) = pair(0.8e-6, frames=8000)
    a, b = c.f_engine(x1, d.n), c.f_engine(x2, d.n)
    rho = np.abs(c.coefficient(c.visibility(a, b), c.visibility(a, a).real, c.visibility(b, b).real))
    assert rho.mean() == pytest.approx(theory.frame_loss(64, 20e6, 0.8e-6), abs=0.01)


def test_a_polyphase_filter_loses_less_than_a_plain_fft():
    """Noise through both filter banks, one input 15 samples late in frames of 64."""
    n, late, rng = 64, 15, np.random.default_rng(3)
    s = rng.standard_normal((n * 20_000 + late, 2)) @ [1, 1j]
    for w, expect in ((np.ones(n), 1 - late / n), (theory.polyphase(n), np.sinc(late / n))):
        out = []
        for x in (s[late:], s[:-late]):
            blocks, taps = x.reshape(-1, n), len(w) // n
            frames = len(blocks) - taps + 1
            out.append(np.fft.fft(sum(blocks[t: t + frames] * w[t * n: (t + 1) * n] for t in range(taps)), axis=1))
        a, b = out
        got = np.mean(np.abs(c.coefficient(c.visibility(a, b), c.visibility(a, a).real, c.visibility(b, b).real)))
        assert got == pytest.approx(theory.filter_loss(w, late), abs=0.01)
        assert got == pytest.approx(expect, abs=0.02)


def test_closure_phase_forgets_the_antennas():
    rng = np.random.default_rng(6)
    d = two_dishes.Array(east_m=(0, 60, 150), cable_s=(0, 11e-9, 35e-9), phase_deg=(10, -95, 70), gain=(1, 1, 1))
    f = [c.f_engine(x, d.n) for x in d.capture(40, 15, 1.0, 4000, rng)]
    v12, v23, v31 = (c.visibility(f[i], f[j]) for i, j in ((0, 1), (1, 2), (2, 0)))
    assert np.abs(np.angle(v12)).max() > 1, "single phases are anything"
    assert np.abs(c.closure_phase(v12, v23, v31)).max() < 0.15, "one point source: the sum is 0"


def test_calibrate_and_track():
    rng = np.random.default_rng(4)
    d = two_dishes.Array()
    cal = observe.calibrate(c, d, rng)
    assert cal["left"][0] == pytest.approx(35e-9, abs=0.3e-9)
    rho = observe.track(c, d, cal["fix"], rng)
    expect = observe.WEAK["power"] / (1 + observe.WEAK["power"])
    v = rho[:, d.band].mean()
    assert abs(v) == pytest.approx(expect, rel=0.12)
    assert abs(np.degrees(np.angle(v))) < 8
    drifting = observe.track(c, d, cal["fix"], np.random.default_rng(5), stop=False)
    assert abs(drifting[:, d.band].mean()) < 0.1 * expect, "without fringe stopping two minutes average to nothing"


def test_quantization_table():
    """Price 2016, table 1, and the 2 over pi of one bit."""
    assert theory.efficiency(2, 1.0) == pytest.approx(2 / np.pi)
    for levels, eta in ((4, 0.88115), (8, 0.96256), (16, 0.98846), (256, 0.99991)):
        assert theory.efficiency(levels, theory.best_step(levels)) == pytest.approx(eta, abs=2e-5)


@pytest.mark.parametrize("levels", [4, 8, 15])
def test_quantization_by_experiment(levels):
    """Correlate quantized noise and compare the signal-to-noise ratio with the unquantized one."""
    rng = np.random.default_rng(7)
    rho, n, runs, step = 0.1, 1000, 6000, theory.best_step(levels)
    s, n1, n2 = (rng.standard_normal((runs, n)) for _ in range(3))
    x, y = (np.sqrt(rho) * s + np.sqrt(1 - rho) * k for k in (n1, n2))
    full = np.mean(x * y, axis=1)
    few = np.mean(theory.quantize(x, levels, step) * theory.quantize(y, levels, step), axis=1)
    assert (few.mean() / few.std()) / (full.mean() / full.std()) == pytest.approx(theory.efficiency(levels, step), rel=0.03)
