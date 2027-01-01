# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks on the module 6 capture helpers: axis, levels, floor, NCO handling."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import first_capture as fc  # noqa: E402


def test_axis_is_centred_on_the_nco():
    f = fc.freq_axis(4096)
    assert f[2048] == pytest.approx(1228.8)
    assert f[1] - f[0] == pytest.approx(2457.6 / 4096)
    assert f[0] == pytest.approx(1228.8 - 1228.8)
    assert fc.freq_axis(32768, nco=1600)[16384] == pytest.approx(1600)


def test_bin_centred_tone_reads_its_amplitude():
    n = 4096
    k = 300
    x = 0.5 * np.exp(2j * np.pi * k * np.arange(n) / n)
    level = fc.spectrum_dbfs(x)
    assert level.max() == pytest.approx(-6.02, abs=0.01)
    assert np.argmax(level) == n // 2 + k


def test_half_bin_tone_loses_under_one_db():
    n = 4096
    x = np.exp(2j * np.pi * 300.5 * np.arange(n) / n)
    loss = -fc.spectrum_dbfs(x).max()
    assert 0.7 < loss < 0.9          # Blackman-Harris scalloping loss, about 0.83 dB


@pytest.mark.parametrize("rf, nco", [(1000, 1228.8), (1500, 1600), (300, 1228.8), (2000, 1600)])
def test_simulated_tone_lands_where_expected(rf, nco):
    x = fc.simulate(rf, nco=nco)
    f, level, floor = fc.peak(x, nco=nco)
    assert abs(f - rf) <= 2457.6 / 4096
    assert level == pytest.approx(20 * np.log10(0.25), abs=1.0)
    assert floor < level - 60


def test_floor_drops_9_db_from_4096_to_32768():
    f1 = fc.peak(fc.simulate(1000, n=4096, seed=3))[2]
    f2 = fc.peak(fc.simulate(1000, n=32768, seed=3))[2]
    assert f1 - f2 == pytest.approx(10 * np.log10(8), abs=0.5)


def test_floor_matches_noise_and_window():
    # Total noise -60 dBFS spread over 4096 bins, widened by the window's 2.0-bin noise bandwidth.
    floor = fc.peak(fc.simulate(1000, n=4096, noise_dbfs=-60, seed=5))[2]
    w = fc.blackman_harris(4096)
    enbw = len(w) * np.sum(w**2) / np.sum(w) ** 2
    assert floor == pytest.approx(-60 + 10 * np.log10(enbw / 4096), abs=0.3)


def test_samples_are_16_bit_words():
    x = fc.simulate(1000)
    assert np.allclose(x.real * 2**15, np.round(x.real * 2**15))
    assert np.abs(x.real).max() <= 1 and np.abs(x.imag).max() <= 1


class FakeBlock:
    def __init__(self):
        self.MixerSettings = {"Freq": -1228.8}
        self.events = []

    def UpdateEvent(self, e):
        self.events.append(e)


def test_set_adc_nco_negates_and_fires_the_event():
    b = FakeBlock()
    fc.set_adc_nco(b, 1600)
    assert b.MixerSettings["Freq"] == -1600
    assert b.events == [1]


def test_cli(capsys):
    assert fc.main(["--simulate"]) == 0
    out = capsys.readouterr().out
    assert "peak at 1000.2 MHz, -12.4 dBFS; floor -93.3 dBFS per bin" in out
    with pytest.raises(SystemExit):
        fc.main(["--simulate", "--n", "8"])


def test_board_defaults_loop_dac_a_into_adc_a(monkeypatch):
    # On the 4x2, transmitter 1 is DAC_A and receiver 3 is ADC_A (module 1's map).
    seen = {}
    def fake(tx, rx, rf, nco, gain, n):
        seen.update(tx=tx, rx=rx)
        return fc.simulate(rf, n=n, nco=nco)
    monkeypatch.setattr(fc, "capture_board", fake)
    assert fc.main(["--board"]) == 0
    assert seen == {"tx": 1, "rx": 3}
