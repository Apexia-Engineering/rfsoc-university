# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks on the module 8 analysis: harmonic placement and the SNR, THD, SFDR and SINAD sums."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import measure as m  # noqa: E402


def test_harmonics_of_1500_land_where_the_nyquist_lab_says():
    got = {k: round(a, 1) for k, a in m.harmonic_lines(1500)}
    assert got == {2: 1915.2, 3: 415.2, 4: 1084.8}          # 5 x 1500 lands at 2330.4, past the passband


def test_harmonics_of_1000():
    assert {k: round(a, 1) for k, a in m.harmonic_lines(1000)} == {2: 2000.0, 3: 1915.2, 4: 915.2}


@pytest.fixture(scope="module")
def sim():
    return m.analyze(m.simulate(), 1500)


def test_snr_matches_the_noise_put_in(sim):
    # Tone 0.25 (-12.04 dBFS); noise -60 dBFS over the full span, 80 % of it in the passband.
    expect = -12.04 + 60 - 10 * math.log10(0.8)
    assert sim.snr_db == pytest.approx(expect, abs=0.3)
    assert m.full_band_snr(sim.snr_db) == pytest.approx(-12.04 + 60, abs=0.3)


def test_thd_sums_the_harmonics(sim):
    expect = 10 * math.log10(10 ** (-6.2) + 10 ** (-5.8))
    assert sim.thd_dbc == pytest.approx(expect, abs=0.3)
    assert [h[2] is None for h in sim.harmonics] == [False, False, True]


def test_sfdr_and_other_lines(sim):
    assert sim.sfdr_dbc == pytest.approx(58.0, abs=0.3)
    assert sim.worst_spur_mhz == pytest.approx(415.2, abs=0.2)
    assert len(sim.others) == 1 and sim.others[0][0] == pytest.approx(1700, abs=0.2)
    assert sim.others[0][1] == pytest.approx(-70, abs=0.5)


def test_sinad_and_enob(sim):
    expect = -10 * math.log10(10 ** (-sim.snr_db / 10) + 10 ** (sim.thd_dbc / 10))
    assert sim.sinad_db == pytest.approx(expect, abs=0.05)
    assert sim.enob == pytest.approx((sim.sinad_db - 1.76) / 6.02)


def test_clean_tone_has_no_thd_and_sfdr_is_the_noise():
    r = m.analyze(m.simulate(harmonics_dbc={}, spur=None), 1500)
    assert r.thd_dbc == float("-inf")
    assert r.sinad_db == pytest.approx(r.snr_db)
    assert r.others == []


def test_short_capture_hides_the_small_spur():
    assert m.analyze(m.simulate(n=4096), 1500).others == []


def test_calibrate():
    assert m.calibrate(-20, -23.4) == pytest.approx(3.4)
    assert m.calibrate(-20, -23.4, cable_loss_db=1.0) == pytest.approx(2.4)


def test_cli(capsys):
    assert m.main(["--simulate"]) == 0
    out = capsys.readouterr().out
    assert "harmonic 3: 3 x tone lands at 415.2 MHz, -58.0 dBc" in out
    assert "not a harmonic: 1699.9 MHz, -69.7 dBc" in out
    assert m.main(["--calibrate", "-20", "-23.4"]) == 0
    assert "add +3.4 dB" in capsys.readouterr().out


def test_board_defaults_loop_dac_a_into_adc_a(monkeypatch):
    # On the 4x2, transmitter 1 is DAC_A and receiver 3 is ADC_A (101 module 1's map).
    seen = {}
    def fake(tx, rx, f, gain, n):
        seen.update(tx=tx, rx=rx)
        return m.simulate(f, n=n)
    monkeypatch.setattr(m, "capture_board", fake)
    assert m.main(["--board"]) == 0
    assert seen == {"tx": 1, "rx": 3}
