# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks on the module 4 calculator, including the worked examples the lesson quotes."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import nyquist as nq  # noqa: E402


@pytest.mark.parametrize("f, z", [(0, 1), (1000, 1), (2457.5, 1), (2457.6, 2), (3000, 2), (6000, 3), (9900, 5)])
def test_zone(f, z):
    assert nq.zone(f) == z


@pytest.mark.parametrize("f, a, flipped", [
    (1000, 1000, False),
    (3000, 1915.2, True),          # zone 2 folds back and flips
    (6000, 1084.8, False),         # zone 3 folds by fs and keeps its orientation
    (4915.2 + 300, 300, False),
    (4915.2 - 300, 300, True),
])
def test_alias(f, a, flipped):
    got, flip = nq.alias(f)
    assert got == pytest.approx(a)
    assert flip is flipped


def test_alias_of_every_zone_lands_in_zone_one():
    for k in range(1, 9):
        a, _ = nq.alias(k * 1234.5)
        assert 0 <= a <= nq.FS / 2


def test_flipped_zone_reverses_a_band():
    lo, _ = nq.alias(2900)
    hi, _ = nq.alias(3100)
    assert lo > hi                  # the upper edge of a zone-2 band lands below the lower edge


def test_dac_images():
    assert nq.dac_images(1000) == pytest.approx([3915.2, 5915.2, 8830.4])


def test_dac_image_aliases_back_onto_the_tone_at_the_same_rate():
    # Why a loopback at equal rates cannot show you a DAC's images.
    for img in nq.dac_images(1000, count=4):
        assert nq.alias(img)[0] == pytest.approx(1000)


def test_nrz_droop():
    assert nq.nrz_droop_db(0) == 0
    assert nq.nrz_droop_db(nq.FS / 2) == pytest.approx(-3.92, abs=0.01)
    assert nq.nrz_droop_db(nq.FS) == -math.inf or nq.nrz_droop_db(nq.FS) < -200


@pytest.mark.parametrize("f", [300, 1000, 1800, 2200, 2400])
def test_loopback_level_lies_between_flat_and_edge(f):
    # Equal rates: on the flat part of a step the ADC reads the DAC's own sample, with no droop at
    # all. On the edge between two steps it reads their average, which is cos(pi f / fs).
    lo, hi = nq.loopback_range_db(f)
    assert hi == pytest.approx(0, abs=0.1)
    assert lo == pytest.approx(20 * math.log10(math.cos(math.pi * f / nq.FS)), abs=0.15 if f < 2300 else 1.5)


def test_half_a_sample_of_delay_takes_the_deepest_dip_away():
    levels = [nq.loopback_db(2200, d / 100) for d in range(100)]
    worst = levels.index(min(levels))
    assert levels[worst] < -15
    assert nq.loopback_db(2200, 0.78) < -15 < -1 < nq.loopback_db(2200, 0.28)
    assert levels[(worst + 50) % 100] > -1


def test_loopback_table(capsys):
    assert nq.main(["--loopback"]) == 0
    assert " 2200.0 MHz   -3.08 dB   -0.1 dB  -15.7 dB" in "\n" + capsys.readouterr().out.replace("\n", "\n ")


@pytest.mark.parametrize("f, mode", [(300, 2), (1900, 2), (1966.08 + 0.1, 1), (2300, 1), (3000, 2), (2600, 1)])
def test_cal_mode_hint(f, mode):
    assert nq.cal_mode_hint(f) == mode


def test_capture_offsets_match_the_base_overlay():
    assert nq.capture_offset(900) == pytest.approx(-328.8)      # S4 module 5
    assert nq.capture_offset(3000) == pytest.approx(686.4)      # zone 2 lands where 1915.2 MHz would


def test_passband_edges():
    assert nq.in_passband(1228.8 + 983.0)
    assert not nq.in_passband(1228.8 + 984.0)
    assert not nq.in_passband(2400)
    assert nq.in_passband(300)


def test_sweep_table_and_cli(capsys):
    t = nq.sweep_table()
    assert "2400.0 MHz" in t and "NO, filter edge" in t
    assert nq.main(["3000"]) == 0
    assert "zone 2, appears at 1915.2 MHz (spectrum flipped), calibration mode 2" in capsys.readouterr().out
    with pytest.raises(ValueError):
        nq.zone(-1)
