# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The simulated bench against textbook formulas. No QICK needed."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from simboard.chip import (ADC_FULL_SCALE, F_DECIMATED, Bench, Cable, Pulse, Qubit, Shot, Window, bloch_map, clip_gain,
                           gaussian)
from simboard.judge import centre

CLEAN = Qubit(t1=1e9, t2=1e9, p_th=0.0)


def excited(q: Qubit, pulses: list[Pulse], end: float) -> float:
    return float(1 - (bloch_map(q, pulses, 0.0, end) @ np.array([0, 0, 1 - 2 * q.p_th, 1.0]))[2]) / 2


def square(turns: float, q: Qubit, t0: float = 0.0, length: float = 0.05, df: float = 0.0, phase: float = 0.0) -> Pulse:
    return Pulse(1, t0, q.f_q + df, np.array([turns / (length * q.rabi)], complex), length, phase)


@pytest.mark.parametrize("turns", [0.1, 0.25, 0.5, 1.0, 1.3])
def test_rabi(turns: float) -> None:
    assert excited(CLEAN, [square(turns, CLEAN)], 0.1) == pytest.approx(np.sin(np.pi * turns) ** 2, abs=1e-6)


def test_detuned_rabi() -> None:
    length, df = 0.05, 12.0
    rate = np.hypot(0.5 / length, df)
    want = (0.5 / length / rate) ** 2 * np.sin(np.pi * rate * length) ** 2
    assert excited(CLEAN, [square(0.5, CLEAN, df=df)], 0.05) == pytest.approx(want, abs=1e-6)


def test_gaussian_turns_by_its_area() -> None:
    env = gaussian(0.02, 0.08, 0.3)
    area = env.real.sum() * 0.002 * CLEAN.rabi
    assert excited(CLEAN, [Pulse(1, 0.0, CLEAN.f_q, env, 0.002)], 0.1) == pytest.approx(np.sin(np.pi * area) ** 2, abs=1e-6)


def test_t1_decay_from_excited() -> None:
    q = Qubit(t1=40.0, t2=60.0)
    p = excited(q, [square(0.5, q, length=0.001)], 80.0)
    assert p == pytest.approx(q.p_th + (1 - 2 * q.p_th) * np.exp(-2), abs=1e-3)


@pytest.mark.parametrize("wait", [0.0, 0.3, 0.5, 1.0])
def test_ramsey_beats_at_the_detuning(wait: float) -> None:
    """Two quarter turns 0.5 MHz off resonance: the second undoes the first when the wait is half a beat."""
    pulses = [square(0.25, CLEAN, 0.0, 0.0001, 0.5), square(0.25, CLEAN, 0.0001 + wait, 0.0001, 0.5)]
    assert excited(CLEAN, pulses, 2.0) == pytest.approx(np.cos(np.pi * 0.5 * wait) ** 2, abs=1e-3)


def test_phase_of_the_second_pulse_counts() -> None:
    half = [square(0.25, CLEAN), square(0.25, CLEAN, 0.06, phase=180.0)]
    assert excited(CLEAN, half, 0.2) == pytest.approx(0.0, abs=1e-6)


@pytest.mark.parametrize("a", [0.5, 1.0, 1.2, 2.0, 20.0])
def test_clipping_keeps_the_fundamental(a: float) -> None:
    t = np.arange(4096) / 4096 * 2 * np.pi
    wave = np.clip(a * np.cos(t), -1, 1)
    assert clip_gain(np.array([a]))[0] == pytest.approx(2 * np.mean(wave * np.cos(t)), abs=1e-4)


def test_cable_amplitude_delay_and_clipping() -> None:
    for gain, want in ((0.5, 0.5), (4.0, float(clip_gain(np.array([4.0]))[0]))):
        b = Bench(Cable(loss_db=0.0, noise=0.0))
        shot = Shot((Pulse(0, 0.0, 500.0, np.array([gain], complex), 0.3),), (Window(0, 0.3, 553, 500.0),), 2.0)
        y = np.abs(b.run([shot], 1, traces=True)[0][0, 0] @ [1, 1j])
        assert y.max() == pytest.approx(want * ADC_FULL_SCALE, abs=1.5)
        on = np.nonzero(y > y.max() / 2)[0] / F_DECIMATED
        assert on[0] == pytest.approx(0.05, abs=0.003) and on[-1] == pytest.approx(0.35, abs=0.003)


def test_unmatched_tone_turns_from_run_to_run() -> None:
    shot = Shot((Pulse(0, 0.0, 500.0, np.array([0.5], complex), 0.5),), (Window(0, 0.4, 100, 500.00001),), 2.0)
    b = Bench(Cable(noise=0.0))
    angles = [np.angle(b.run([shot], 1)[0][0, 0] @ [1, 1j]) for _ in range(6)]
    assert np.ptp(angles) > 0.5


def read_shot(q: Qubit, turns: float, period: float = 400.0, freq: float | None = None, length: float = 2.5) -> Shot:
    f = q.f_r + q.chi2 / 2 if freq is None else freq
    n = int(length * F_DECIMATED)
    drive = (square(turns, q),) if turns else ()
    return Shot((*drive, Pulse(0, 0.06, f, np.full(1, 0.1 + 0j), length)), (Window(0, 0.06 + q.delay, n, f),), period)


def test_resonator_settles_where_the_formula_says() -> None:
    q = Qubit(noise=0.0, t1=1e9, p_th=0.0)
    f = q.f_r + 0.3
    y = Bench(q).run([read_shot(q, 0.0, freq=f, length=5.0)], 1, traces=True)[0][0, 0] @ [1, 1j]
    want = 0.1 * 10 ** (-q.loss_db / 20) * ADC_FULL_SCALE / (1 - 2j * 0.3 / q.kappa)
    assert y[-200:].mean() == pytest.approx(want, abs=0.3)


def test_two_blobs_and_the_floor_from_t1() -> None:
    """The errors of a readout in a noiseless amplifier are the idle population and decay during the window."""
    q = Qubit(noise=1e-3)
    g, e = (Bench(q, seed=s).run([read_shot(q, t)], 6000)[0][:, 0] @ [1, 1j] for s, t in ((1, 0.0), (2, 0.5)))
    lo, hi = centre(g), centre(e)
    side = np.real((np.stack([g, e]) - (lo + hi) / 2) * np.conj(hi - lo)) > 0
    assert side[0].mean() == pytest.approx(q.p_th, abs=0.01)
    assert 1 - side[1].mean() == pytest.approx(q.p_th + 2.5 / (2 * q.t1), abs=0.01)


def test_short_period_leaves_the_qubit_warm() -> None:
    q = replace(Qubit(), noise=0.0)
    got = {}
    for period in (400.0, 20.0):
        y = Bench(q).run([read_shot(q, 0.5, period)], 4000)[0][:, 0] @ [1, 1j]
        ref = [Bench(replace(q, p_th=p, t1=1e9)).run([read_shot(q, 0.0)], 1)[0][0, 0] @ [1, 1j] for p in (0.0, 1.0)]
        got[period] = np.mean(np.abs(y - ref[1]) < np.abs(y - ref[0]))
    assert got[400.0] > 0.92 and got[20.0] < 0.65


def test_a_pulse_into_the_window_is_refused() -> None:
    q = Qubit()
    shot = Shot((square(0.5, q, t0=0.5), *read_shot(q, 0.0).pulses), read_shot(q, 0.0).windows, 100.0)
    with pytest.raises(ValueError, match="readout window"):
        Bench(q).run([shot], 1)


def test_detuned_drive_leaves_the_right_phase() -> None:
    """A weak drive, off resonance: the small tilt it makes has a closed form, with a sign that matters."""
    weak, df, end = 0.0004, 1.7, 0.4
    m = bloch_map(CLEAN, [Pulse(1, 0.0, CLEAN.f_q + df, np.array([weak], complex), end)], 0.0, end)
    rate, d = 2 * np.pi * CLEAN.rabi * weak, 2 * np.pi * df
    x, y = (m @ np.array([0, 0, 1, 1.0]))[:2]
    assert x == pytest.approx(rate * (1 - np.cos(d * end)) / d, rel=0.02)
    assert y == pytest.approx(-rate * np.sin(d * end) / d, rel=0.02)


def test_coherence_fades_with_t2_during_a_pulse_too() -> None:
    q = Qubit(t1=80.0, t2=30.0)
    far = Pulse(1, 0.0, q.f_q + 500.0, np.array([1e-4], complex), 45.0)
    x, y = (bloch_map(q, [far], 0.0, 45.0) @ np.array([1.0, 0, 0, 1]))[:2]
    assert np.hypot(x, y) == pytest.approx(np.exp(-1.5), rel=0.01)
