# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import os
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB / os.environ.get("C250_SRC", "work")), str(LAB)]
import clock  # noqa: E402
import parts  # noqa: E402


def table(part):
    return zip(*part["noise"])


def test_scaling():
    assert clock.scale_db(10e6, 4915.2e6) == pytest.approx(53.83, abs=0.01)
    assert clock.scale_db(7864.32e6, 491.52e6) == pytest.approx(-24.08, abs=0.01)


def test_power_sum():
    assert clock.power_sum(-120, -120) == pytest.approx(-116.99, abs=0.01)
    assert clock.power_sum(-120, -140) == pytest.approx(-119.96, abs=0.01)


def test_pll_noise_is_tis_formula():
    # far inside the loop but away from 1/f: N = 320 from 24.576 MHz
    assert clock.pll_noise(1e9, 7864.32e6, 24.576e6, -236, -400) == pytest.approx(-111.99, abs=0.01)
    assert clock.pll_noise(1e4, 7864.32e6, 24.576e6, -400, -129) == pytest.approx(-111.09, abs=0.01)


def test_ten_times_the_phase_detector_rate_is_worth_10_db():
    slow = clock.pll_noise(1e9, 7864.32e6, 24.576e6, -236, -400)
    fast = clock.pll_noise(1e9, 7864.32e6, 245.76e6, -236, -400)
    assert slow - fast == pytest.approx(10.0, abs=1e-6)


def test_jitter_of_a_flat_floor():
    # 2 * 1e-15 * 1e7 = 2e-8 rad^2, 141 urad, at 100 MHz
    assert clock.rms_jitter_fs([1e3, 1e8], [-150, -150], 100e6, 1e3, 1e7) == pytest.approx(225.1, rel=0.002)


def test_jitter_reproduces_tis_own_numbers():
    """Integrating the table must give the jitter printed in the same data sheet."""
    x, y = table(parts.LMK)
    assert clock.rms_jitter_fs(x, y, parts.LMK["f"], 12e3, 20e6) == pytest.approx(parts.LMK_JITTER_FS, rel=0.05)
    x, y = table(parts.LMX_7G5)
    assert clock.rms_jitter_fs(x, y, parts.LMX_7G5["f"], 100, 100e6) == pytest.approx(parts.LMX_7G5_JITTER_FS, rel=0.10)


def test_dividing_does_not_change_jitter():
    x, y = map(list, table(parts.LMX_7G5))
    down = [v + clock.scale_db(7.5e9, 7.5e9 / 16) for v in y]
    a = clock.rms_jitter_fs(x, y, 7.5e9, 12e3, 20e6)
    assert clock.rms_jitter_fs(x, down, 7.5e9 / 16, 12e3, 20e6) == pytest.approx(a, rel=1e-6)


def test_sine_slew():
    assert clock.min_sine_vppd(491.52e6, 4.0) == pytest.approx(2.59, abs=0.005)
    assert clock.min_sine_vppd(245.76e6, 4.0) > parts.RF_CLOCK_VPPD[1]


def test_the_loop_filter_reproduces_amds_figures():
    """AMD lists five parts, and 32.7 kHz with 69 degrees at a 15 GHz VCO. The model must turn one into the other."""
    amd = parts.LMX_LOOP_AMD
    bandwidth, margin = clock.loop_point(amd["f_pd"], amd["f_vco"])
    assert bandwidth == pytest.approx(amd["bandwidth"], rel=0.01)
    assert margin == pytest.approx(amd["margin_deg"], abs=1)


def test_bandwidth_follows_charge_pump_and_phase_detector():
    slow, _ = clock.loop_point(24.576e6)
    assert slow == pytest.approx(23.1e3, rel=0.01)                  # the same parts at 7864 MHz
    assert clock.loop_point(24.576e6, icp=15e-3)[0] == pytest.approx(clock.loop_point(122.88e6)[0], rel=0.001)
    assert clock.loop_point(245.76e6, icp=15e-3)[1] < 5             # almost an oscillator


@pytest.mark.parametrize("settings, fs", [({}, 156.2), ({"icp": 15e-3}, 98.0), ({"f_pd": 122.88e6}, 93.7), ({"bandwidth": 200e3}, 90.6)])
def test_totals_quoted_in_the_lesson(settings, fs):
    assert clock.total_fs(**settings) == pytest.approx(fs, abs=0.1)


def test_budget_at_the_ends():
    """Close in the reference rules, far out the VCO and the divider do."""
    near, far = clock.budget(1e3), clock.budget(1e7)
    assert max(near, key=near.get) == "reference"
    assert max(far, key=far.get) == "divider"
