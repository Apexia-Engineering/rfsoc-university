# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The model's formulas against plain samples, and the three behaviours the lesson describes."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sub_adc as s  # noqa: E402


def spectrum(x):
    return 2 * np.fft.fft(x) / len(x)


def test_images_land_where_the_formula_says():
    adc = s.SubAdc(skew_fs=500.0, gain_rms=3e-3)
    n = 1 << 15
    k = 9999
    adc.f = k * s.FS / n
    got = spectrum(adc.sample(n, noise_dbfs=-200)) / 10 ** (adc.level / 20)
    want = adc.images()
    for m in range(8):
        assert abs(got[(k + m * n // 8) % n] - want[m]) < 1e-6


def test_step_and_size_averages():
    """With a tone the averages are as computed; with noise they scatter by sqrt(pi/2 - 1)/sqrt(n)."""
    adc = s.SubAdc(skew_fs=3000.0)
    x = adc.sample(1 << 19, noise_dbfs=-200)
    step = np.abs(np.diff(x, prepend=x[-1])).reshape(-1, 8).mean(axis=0)
    _, want = adc.measure(True)
    assert step / step.mean() == pytest.approx(want / want.mean(), abs=3e-4)
    rng = np.random.default_rng(0)
    means = np.abs(rng.normal(size=(2000, 1024))).mean(axis=1)
    assert means.std() / means.mean() == pytest.approx(np.sqrt(np.pi / 2 - 1) / 32, rel=0.06)


def test_the_loops_remove_the_spurs():
    adc = s.SubAdc()
    before = adc.worst_spur_dbc()
    s.run(adc, [(12, True, False)])
    assert before > -80 and adc.worst_spur_dbc() < -100


def test_a_pause_moves_the_phase_unless_frozen():
    moved = []
    for freeze in (False, True):
        adc = s.SubAdc()
        s.run(adc, [(8, True, False)])
        zero = adc.channel_phase()
        s.run(adc, [(20, False, freeze)])
        moved.append(abs(adc.channel_phase() - zero))
    assert moved[0] > 0.1 and moved[1] == 0


def test_frozen_calibration_goes_stale_with_temperature():
    adc = s.SubAdc()
    s.run(adc, [(12, True, False)])
    adc.frozen = True
    assert adc.worst_spur_dbc(0) < adc.worst_spur_dbc(10) < adc.worst_spur_dbc(30)


def test_phase_depends_on_the_input_only_at_special_frequencies():
    adc = s.SubAdc(skew_fs=500.0)
    n = 1 << 14
    for k, special in ((5000, False), (n // 16 * 5, True)):       # 5 fs/16 = 1536 MHz
        err = []
        for theta in np.radians([0, 45, 90, 135]):
            x = adc.sample(n, theta, noise_dbfs=-200, f=k * s.FS / n)
            err.append(np.degrees(np.angle(np.fft.fft(x)[k] * np.exp(-1j * theta))))
        assert (np.ptp(err) > 0.01) == special
