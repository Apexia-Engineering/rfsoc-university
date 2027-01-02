# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks on cascade.py: single stages, textbook limits, then the worked chain of module 8."""
import math
import os
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB / os.environ.get("F5_SRC", "work")))
import cascade as c  # noqa: E402
from cascade import Stage  # noqa: E402


def test_noise_figure_of_the_rf_adc():
    assert c.adc_noise_figure(1.0, -154.0) == pytest.approx(20.98, abs=0.01)


def test_one_stage_is_itself():
    assert c.friis([Stage("amp", 20, 3)]) == pytest.approx(3.0)
    assert c.cascade_iip3([Stage("amp", 20, 3, 10)]) == pytest.approx(10.0)


def test_loss_in_front_adds_to_the_noise_figure_decibel_for_decibel():
    amp = Stage("amp", 20, 2)
    assert c.friis([Stage("cable", -3, 3), amp]) == pytest.approx(5.0)


def test_gain_in_front_hides_what_follows():
    noisy = Stage("RF-ADC", 0, 21)
    assert c.friis([Stage("amp", 10, 2), noisy]) > c.friis([Stage("amp", 30, 2), noisy])
    assert c.friis([Stage("amp", 60, 2), noisy]) == pytest.approx(2.0, abs=0.01)


def test_ip3_moves_to_the_input_by_the_gain_in_front():
    assert c.cascade_iip3([Stage("amp", 20, 2), Stage("RF-ADC", 0, 21, 30)]) == pytest.approx(10.0)


def test_two_equal_ip3s_cost_three_db():
    assert c.cascade_iip3([Stage("a", 0, 1, 10), Stage("b", 0, 1, 10)]) == pytest.approx(6.99, abs=0.01)


def test_passive_chain_has_no_ip3():
    assert c.cascade_iip3([Stage("filter", -2, 2)]) == math.inf


def test_im3_follows_two_db_per_db():
    assert c.im3_dbc(-7, 29) == pytest.approx(-72)      # DS926, 3.5 GHz, in dBFS
    assert c.im3_dbc(-9, 29) == pytest.approx(-76)      # and the next line of the table


def test_sensitivity():
    assert c.sensitivity_dbm(0, 1, 0) == pytest.approx(-173.98)
    assert c.sensitivity_dbm(3, 1e6, 10) == pytest.approx(-100.98)


def test_the_worked_chain():
    r = c.summary(*c.load())
    assert r["gain_db"] == pytest.approx(27.0)
    assert r["nf_db"] == pytest.approx(3.15, abs=0.01)
    assert r["iip3_dbm"] == pytest.approx(0.2, abs=0.05)
    assert r["full_scale_in_dbm"] == pytest.approx(-26.0)
    assert r["noise_rise_db"] == pytest.approx(9.2, abs=0.05)


def test_the_attenuator_trades_noise_figure_for_headroom():
    a = c.summary(*c.load())
    b = c.summary(*c.load(dsa_db=10))
    assert b["full_scale_in_dbm"] - a["full_scale_in_dbm"] == pytest.approx(10.0)
    assert b["nf_db"] == pytest.approx(6.35, abs=0.01)
    assert b["iip3_dbm"] > a["iip3_dbm"]
