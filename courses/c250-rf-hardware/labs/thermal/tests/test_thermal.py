# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import os
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB / os.environ.get("C250_SRC", "work")))
import thermal as th  # noqa: E402


def test_air_rise():
    assert th.air_rise_c(100, 20) == pytest.approx(8.89, abs=0.01)


def test_thin_air_carries_less():
    assert th.air_rise_c(100, 20, 3000) / th.air_rise_c(100, 20) == pytest.approx(1.445, abs=0.005)


def test_fan_point_lies_on_both_curves():
    q = th.fan_point(60.0, 40.0, 0.06)
    assert 60 * (1 - q / 40) == pytest.approx(0.06 * q * q)
    assert 0 < q < 40


def test_two_paths_conserves_heat():
    tj, tb, up = th.two_paths(43, 40, 30, 0.9)
    assert up + (tb - 30) / th.THETA_BOARD_AIR == pytest.approx(83)


def test_without_the_board_path_it_is_one_resistor():
    tj, _, up = th.two_paths(50, 0, 25, 0.8, theta_jb=1e9)
    assert tj == pytest.approx(65, abs=1e-3) and up == pytest.approx(50, abs=1e-3)


def test_a_cool_board_helps_and_a_hot_one_hurts():
    alone = 25 + 43 * 0.9
    assert th.two_paths(43, 0, 25, 0.9)[0] < alone - 5
    assert th.two_paths(20, 80, 25, 0.9)[0] > 25 + 20 * 0.9 + 5


def test_settle_finds_the_fixed_point():
    t, w = th.settle(lambda p: 25 + p, 30, 5)
    assert t == pytest.approx(25 + w) and w == pytest.approx(30 + 5 * 2 ** ((t - 25) / th.STATIC_DOUBLES_EVERY_C), rel=1e-5)


def test_settle_reports_runaway():
    assert th.settle(lambda p: 25 + 2.5 * p, 30, 10) is None


def test_the_four_estimates():
    top_only, warm_air, board, leakage = (x for _, x in th.estimates())
    assert top_only == pytest.approx(71.9, abs=0.1)
    assert warm_air - top_only == pytest.approx(5.1, abs=0.1)
    assert board < warm_air                                 # here the board is a little cooler than the die
    assert leakage == pytest.approx(81.8, abs=0.1)
