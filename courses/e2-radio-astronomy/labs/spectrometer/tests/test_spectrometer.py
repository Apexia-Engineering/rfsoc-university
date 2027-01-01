# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks on spectrometer.py: tones and noise with known answers, then a short observation."""
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB), str(LAB.parent)]
import e2lab  # noqa: E402
import telescope  # noqa: E402

s = e2lab.load(__file__, "spectrometer")


def db(x):
    return 10 * np.log10(x)


def tone(channel, n, frames, taps=4):
    """A complex tone `channel` channels above the centre of the band."""
    return np.exp(2j * np.pi * channel * np.arange((frames + taps - 1) * n) / n)


def test_prototype():
    w = s.prototype(64, 4)
    assert w.shape == (256,)
    assert np.allclose(w, w[::-1]), "the filter must be symmetric"
    assert np.argmax(w) in (127, 128)
    assert w.sum() / 64 == pytest.approx(1.0, abs=0.01), "the gain at the centre of a channel is about 1"
    assert np.allclose(s.prototype(32, 1), np.hamming(32) * np.sinc((np.arange(32) + 0.5) / 32 - 0.5))


def test_frames_overlap():
    _, frames = s.accumulate(np.ones(64 * 10, complex), s.prototype(64, 4), 64)
    assert frames == 7, "a new frame starts every n samples, not every n * taps"


def test_tone_lands_in_its_channel():
    n, w = 64, s.prototype(64, 4)
    for ch in (-20, 0, 5):
        p, k = s.accumulate(tone(ch, n, 10), w, n)
        assert k == 10
        assert np.argmax(p) == ch + n // 2, f"a tone {ch} channels from the centre is in the wrong place"


def test_leakage_and_edges():
    n, w = 64, s.prototype(64, 4)
    ref = s.accumulate(tone(3, n, 20), w, n)[0].max()
    p = db(s.accumulate(tone(3.5, n, 20), w, n)[0] / ref + 1e-30)
    assert p[3 + 32] == pytest.approx(-6.1, abs=0.2) and p[4 + 32] == pytest.approx(-6.1, abs=0.2)
    far = [c for c in range(n) if abs(c - 32 - 3.5) > 3]
    assert p[far].max() < -60, "two channels further on a polyphase filter must be 60 dB down"
    p = db(s.accumulate(tone(3.25, n, 20), w, n)[0] / ref + 1e-30)
    assert p[3 + 32] == pytest.approx(-0.7, abs=0.1), "a quarter of a channel off centre costs 0.7 dB"
    assert p[far].max() < -60, "leakage a quarter of a channel off centre: are the taps in the right order?"
    fft = db(s.accumulate(tone(3.5, n, 20), np.ones(n), n)[0] / n ** 2)
    assert fft[far].max() > -25, "a plain FFT leaks: one tap and no window should show it"


def test_noise_is_flat_and_averages_down():
    n, w = 64, s.prototype(64, 4)
    rng = np.random.default_rng(3)
    x = (rng.normal(size=n * 20003) + 1j * rng.normal(size=n * 20003)) / np.sqrt(2)
    p, k = s.accumulate(x, w, n)
    p = p / k / np.sum(w ** 2)
    assert p.mean() == pytest.approx(1, abs=0.005)
    assert np.std(p) * np.sqrt(k) == pytest.approx(1.026, abs=0.25)


def test_axes():
    f = s.sky_frequency(512, 2.4, 1420.0)
    assert f[256] == 1420.0 and f[0] == pytest.approx(1418.8) and f[257] - f[256] == pytest.approx(0.0046875)
    assert s.velocity_kms(s.F_HI) == 0
    assert s.velocity_kms(1420.0) == pytest.approx(85.64, abs=0.01), "lower frequency: moving away, positive"


def test_calibration_removes_the_receiver():
    gain = np.array([1.0, 3.0, 0.2])
    assert s.calibrate(gain * 66, gain * 60, 60.0) == pytest.approx([6, 6, 6])


@pytest.mark.parametrize("shift_khz", [0, 300])
def test_finds_the_line_wherever_the_lo_is(shift_khz):
    w, lo = s.prototype(telescope.N, telescope.TAPS), telescope.LO + shift_khz / 1000
    on, k = telescope.observe(True, lo, 6000, 11, w)
    off, _ = telescope.observe(False, lo, 6000, 12, w)
    f = s.sky_frequency(telescope.N, telescope.FS, lo)
    peak, error, centre, rms = telescope.find_line(s.velocity_kms(f), s.calibrate(on, off, telescope.TSYS))
    assert rms == pytest.approx(telescope.TSYS * np.sqrt(2 / k), rel=0.25)
    assert peak / error > 5
    assert peak == pytest.approx(telescope.LINE["peak"], abs=4 * error)
    assert centre == pytest.approx(telescope.LINE["centre"], abs=5)
