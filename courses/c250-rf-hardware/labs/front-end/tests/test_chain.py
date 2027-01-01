# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import os
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB / os.environ.get("C250_SRC", "work")), str(LAB)]
import chain  # noqa: E402
import parts  # noqa: E402

D = {k[0]: v for k, v in parts.DESIGNS.items()}


def test_a_lone_pad_has_a_noise_figure_equal_to_its_loss():
    assert chain.noise_figure_db([parts.pad(6)]) == pytest.approx(6.0)


def test_loss_in_front_adds_decibel_for_decibel():
    assert chain.noise_figure_db([parts.pad(6), parts.LNA]) == pytest.approx(7.7, abs=1e-6)


def test_loss_behind_gain_costs_less():
    assert chain.noise_figure_db([parts.LNA, parts.pad(6)]) == pytest.approx(1.968, abs=0.002)


def test_noise_figure_never_below_the_first_loss():
    for st in D.values():
        assert chain.noise_figure_db(st) > st[0].nf_db


def test_levels_small_signal_follow_the_gains():
    lv = chain.input_levels(D["C"], -60)
    assert len(lv) == len(D["C"])
    assert lv == pytest.approx([-60, -60.4, -45.4, -51.4, -52.2, -53.4], abs=1e-3)


def test_levels_in_an_accident_saturate():
    lv = chain.input_levels(D["B"], 30)
    assert lv[1] == pytest.approx(16.9, abs=0.01)           # not the 9 dBm of the flat leakage line
    assert lv[2] == pytest.approx(21.0, abs=0.1)            # the LNA cannot give more than it has


def test_margins():
    m = chain.margins(D["B"], 30)
    assert m[0] == pytest.approx(4.9, abs=0.01)
    assert m[1] == pytest.approx(3.1, abs=0.01)
    assert m[-1] < 0                                        # the LNA survives and then destroys the ADC


def test_which_designs_survive():
    ok = {k: bool(min(chain.margins(st, 30)) >= 0) for k, st in D.items()}
    assert ok == {"A": False, "B": False, "C": True, "D": True, "E": False, "F": True}   # in E the first LNA kills the second


def test_full_scale_at_the_antenna():
    assert chain.full_scale_at_antenna(D["A"]) == pytest.approx(-12.0)
    assert chain.full_scale_at_antenna(D["C"]) == pytest.approx(-5.6)


def test_models_match_the_data_sheets():
    """parts.py, not your code: 1 dB compression at +20 dBm out, and the limiter's 1 dB point near +8 dBm in."""
    pin = 20 - parts.LNA.gain_db + 1
    assert parts.LNA.out(pin) == pytest.approx(20, abs=0.05)
    assert 8 - parts.LIMITER.out(8) == pytest.approx(1.1)
    assert parts.adc().nf_db == pytest.approx(21.0)
