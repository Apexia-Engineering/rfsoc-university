# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""201 module 4: the skew tool on captures whose answer is known, and against its noise limits."""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import skew as s  # noqa: E402

FS = 4915.2
T1 = s.sample_ps(FS)
F = s.DEFAULT_TONES


def measure(**kw):
    a, b = s.simulate(freqs_mhz=F, fs_msps=FS, **kw)
    return s.phase_slope(F, s.phase_difference(a, b, F, FS), 64 * T1), s.cross_spectrum(a, b, FS) * T1


def test_units():
    assert T1 == pytest.approx(203.4505, abs=1e-4)
    assert s.degrees(T1, 1000) == pytest.approx(73.242, abs=1e-3)
    assert s.degrees(T1, FS / 2) == pytest.approx(180)
    assert s.cable_mm(1000 / (0.299792458 * 0.7) / 1000) == pytest.approx(1.0)


@pytest.mark.parametrize("k", [-40, -16, -1, 0, 1, 8, 16, 40])
def test_whole_samples(k):
    slope, xc = measure(skew_samples=k)
    assert slope.skew_ps == pytest.approx(k * T1, abs=0.02)
    assert xc == pytest.approx(k * T1, abs=0.02)
    assert abs(slope.intercept_deg) < 0.02


@pytest.mark.parametrize("ps", [-70.0, -3.0, 0.5, 12.0, 101.7])
def test_fractions_of_a_sample(ps):
    slope, xc = measure(skew_samples=2, extra_ps=ps)
    assert slope.skew_ps == pytest.approx(2 * T1 + ps, abs=0.02)
    assert xc == pytest.approx(2 * T1 + ps, abs=0.05)


def test_inverted_channel_is_180_degrees_at_0_hz_and_no_delay():
    slope, xc = measure(skew_samples=0, invert=True)
    assert abs(slope.skew_ps) < 0.02 and abs(xc) < 0.02
    assert abs(abs(slope.intercept_deg) - 180) < 0.02


def test_nco_phase_moves_the_intercept_not_the_slope():
    slope, _ = measure(skew_samples=1, phase_deg=65)
    assert slope.skew_ps == pytest.approx(T1, abs=0.02)
    assert slope.intercept_deg == pytest.approx(65, abs=0.02)


def test_how_close_the_closest_tones_must_be():
    """64 samples at 4915.2 MSPS are 13.02 ns, so 38.4 MHz is the widest gap that still tells +64 from -64."""
    limit = 64 * skew.sample_ps(4915.2)
    for gap, good in ((38.3, True), (38.5, False)):
        f = [200.0, 200.0 + gap, 900.0]
        late = skew.wrap(-skew.degrees(-0.97 * limit, np.array(f)))
        if good:
            assert skew.phase_slope(f, late, limit).skew_ps == pytest.approx(-0.97 * limit, abs=1e-3)
        else:
            with pytest.raises(ValueError, match="ambiguous"):
                skew.phase_slope(f, late, limit)


def test_refuses_to_guess_when_tones_are_too_far_apart():
    with pytest.raises(ValueError, match="ambiguous"):
        s.phase_slope([200, 700, 1200], [0, 0, 0], 64 * T1)


def test_one_tone_cannot_see_a_whole_period():
    """A 250 MHz tone at 4 GSPS repeats every 16 samples: a slip of 16 leaves no trace at all."""
    n = np.arange(8192)
    a = np.sin(2 * np.pi * 250 / 4000 * n)
    b = np.sin(2 * np.pi * 250 / 4000 * (n - 16))
    assert s.whole_samples(a, b) == 0
    assert abs(s.phase_difference(a, b, [250.0], 4000)[0]) < 1e-6


def test_tones_on_a_common_grid_fool_an_unlimited_search():
    """Odd multiples of 10 MHz repeat, upside down, every 50 ns. Half a sample is enough to lose the
    right peak if the search is allowed to go that far."""
    grid = [210.0, 230.0, 310.0, 450.0, 590.0, 730.0, 890.0, 1030.0, 1170.0, 1310.0, 1430.0]
    a, b = s.simulate(0.3, grid, FS, 16384, 90.0, bits=16)
    assert s.whole_samples(a, b, max_lag=64) == 0
    assert abs(s.whole_samples(a, b, max_lag=300)) == 246  # 50 ns is 245.76 samples


def test_noise_limit_is_met_and_not_beaten():
    """400 noisy captures: the spread sits on the Cramer-Rao bound, give or take its own uncertainty."""
    n, snr, f = 1024, 20.0, 1000.0
    got = [s.phase_difference(*s.simulate(0, [f], FS, n, snr, seed=i), [f], FS)[0] for i in range(400)]
    ratio = np.std(got) / s.sigma_phase_deg(n, snr)
    assert 0.9 < ratio < 1.12  # 400 trials know a standard deviation to about 3.5 %
    few = [211.0, 229.0, 587.0, 1031.0, 1433.0]
    got = []
    for i in range(300):
        a, b = s.simulate(0, few, FS, n, snr, seed=i)
        got.append(s.phase_slope(few, s.phase_difference(a, b, few, FS), 64 * T1).skew_ps)
    assert 0.88 < np.std(got) / s.sigma_skew_slope_ps(few, n, snr) < 1.15


def test_parabola_is_biased_and_the_cross_spectrum_is_not():
    """Same capture, no noise to speak of: only the method differs."""
    err_p, err_x = [], []
    for frac in np.arange(-0.5, 0.5, 0.125):
        a, b = s.simulate(frac, F, FS, 16384, 90.0, bits=16)
        err_p.append((s.parabola(a, b) - frac) * T1)
        err_x.append((s.cross_spectrum(a, b, FS) - frac) * T1)
    assert np.max(np.abs(err_x)) < 0.01
    assert np.max(np.abs(err_p)) > 1.0


def test_jump_statistics():
    assert s.jump_bound(10) == pytest.approx(0.2589, abs=1e-4)
    assert s.jump_bound(10) == pytest.approx(1 - 0.05 ** (1 / 10), abs=1e-9)
    assert (s.trials_for(0.1), s.trials_for(0.01), s.trials_for(0.001)) == (29, 299, 2995)
    assert s.jump_bound(100, jumps=2) > s.jump_bound(100)


def test_separate_dac_from_adc():
    dac, adc = np.array([0, 203.5, -40.0, 11.0]), np.array([0, 5.0, 410.0])
    m = 2300 + dac[:, None] + adc[None, :]
    d, a = s.separate(m)
    assert d == pytest.approx(dac) and a == pytest.approx(adc)


def test_complex_captures():
    n = np.arange(4096)
    f = [-997.0, -853.0, -701.0, -683.0, -307.0, -101.0, 149.0, 383.0, 619.0, 907.0]
    fs = 2457.6
    def ch(tau):
        return sum(np.exp(2j * np.pi * fi / fs * (n - tau)) for fi in f)
    got = s.phase_slope(f, s.phase_difference(ch(0), ch(3.25), f, fs), 50 * s.sample_ps(fs))
    assert got.skew_ps == pytest.approx(3.25 * s.sample_ps(fs), abs=0.01)
    assert math.isclose(s.cross_spectrum(ch(0), ch(3.25), fs), 3.25, abs_tol=0.01)
