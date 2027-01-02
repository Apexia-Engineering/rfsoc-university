# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import field  # noqa: E402
import lines  # noqa: E402


# M. Steer, Microwave and RF Design: Transmission Lines, microstrip tables
@pytest.mark.parametrize("u, er, z0, ee", [(1, 1, 126.5, 1.0), (1, 2, 98.64, 1.645), (1, 10, 48.86, 6.705), (10, 10, 9.93, 8.556),
                                           (2.056, 4, 50.0, 3.077), (0.954, 10, 50.0, 6.679), (600 / 635, 4.1, 75.3, 2.967)])
def test_microstrip_against_published_table(u, er, z0, ee):
    z, e = lines.microstrip(u, 1.0, er)
    assert z == pytest.approx(z0, rel=0.002)
    assert e == pytest.approx(ee, rel=0.002)


# Rogers design note 3.2.1, edge-coupled examples: board thickness each side, gap, width in inches
@pytest.mark.parametrize("er, board, s, w, db, z0", [(2.20, 0.031, 0.005, 0.025, 9.74, 68.53), (2.94, 0.030, 0.005, 0.020, 9.30, 64.96), (10.2, 0.025, 0.005, 0.010, 8.89, 43.78)])
def test_coupled_stripline_against_rogers(er, board, s, w, db, z0):
    ze, zo = lines.coupled_stripline(w, s, 2 * board, er)
    assert (ze * zo) ** 0.5 == pytest.approx(z0, rel=0.005)
    assert lines.coupling_db(ze, zo) == pytest.approx(-db, abs=0.05)


def test_far_apart_the_pair_is_two_single_traces():
    ze, zo = lines.coupled_stripline(1.0, 20.0, 2.0, 3.0)
    assert ze == pytest.approx(zo) and zo == pytest.approx(lines.stripline(1.0, 2.0, 3.0))


@pytest.mark.parametrize("w, b, er", [(0.6, 1.0, 3.1), (1.5, 1.0, 2.2)])
def test_stripline_against_the_field_solver(w, b, er):
    assert field.stripline_single(w, b, er) == pytest.approx(lines.stripline(w, b, er), rel=0.01)


def test_thick_stripline_against_the_field_solver():
    assert field.stripline_single(0.6, 1.0, 3.1, t=0.1, cell=0.05) == pytest.approx(lines.stripline(0.6, 1.0, 3.1, 0.1), rel=0.015)


def test_microstrip_against_the_field_solver():
    assert field.microstrip_single(2.0, 1.0, 4.4) == pytest.approx(lines.microstrip(2.0, 1.0, 4.4)[0], rel=0.02)


def test_coupled_stripline_against_the_field_solver():
    ze, zo = field.stripline_pair(0.6, 0.4, 0.5, 0.5, 0.0, 3.1, 3.1, cell=0.1)
    e, o = lines.coupled_stripline(0.6, 0.4, 1.0, 3.1)
    assert ze == pytest.approx(e, rel=0.01) and zo == pytest.approx(o, rel=0.01)


def test_amds_sample_stackup_is_100_ohms():
    """UG583: 5.8 mil traces, 15 mil gap, the target is 100 ohms within 7 percent."""
    _, zo = field.stripline_pair(5.8, 15.2, 5.4, 5.0, 0.6, 3.17, 3.08, guard_gap=15.0)
    assert 2 * zo == pytest.approx(100, rel=0.07)


def test_near_end_crosstalk_peaks_and_vanishes():
    quarter = lines.C0 / 2e9 / 4
    assert lines.near_end_db(-38, quarter, 2e9, 1.0) == pytest.approx(-38, abs=0.01)
    assert lines.near_end_db(-38, 2 * quarter, 2e9, 1.0) < -120
    # a strong coupler at an eighth of a wavelength: power k^2 / (2 - k^2)
    assert lines.near_end_db(-3, quarter / 2, 2e9, 1.0) == pytest.approx(-4.76, abs=0.01)


def test_amds_spacing_rule_is_a_voltage():
    assert lines.amd_rule_db(1, 1) == pytest.approx(-6.02, abs=0.01)       # half the voltage at s = h
    assert lines.amd_rule_db(10, 1) == pytest.approx(-40.1, abs=0.05)      # 40 dB for ten times the distance


def test_width_solver():
    w = lines.width_for(50, lambda w: lines.microstrip(w, 1.5, 4.4)[0])
    assert w == pytest.approx(2.87, abs=0.01)


def test_loss_and_stub():
    # 25.4 mm at 6 GHz, er 3.49, tan d 0.006 (the dielectric part only)
    assert lines.dielectric_loss_db(0.0254, 6e9, 3.49, 0.006) == pytest.approx(0.1555, abs=0.001)
    assert lines.quarter_wave_stub_hz(1.5e-3, 3.5) == pytest.approx(26.7e9, rel=0.01)
