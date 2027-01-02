# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks on the module 7 helpers: DAC level, NCO wrapping, gain sweep and phase checks."""
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import first_transmit as ft  # noqa: E402


def test_gain_register_matches_the_driver():
    assert ft.gain_register(0.5) == 16383
    assert ft.gain_register(1.0) == 0x7FFF
    with pytest.raises(ValueError):
        ft.gain_register(1.2)


@pytest.mark.parametrize("gain, frac", [(0.5, 0.7071), (1 / math.sqrt(2), 1.0), (1.0, 1.4142)])
def test_both_rails_carry_the_gain(gain, frac):
    assert ft.dac_fraction(gain) == pytest.approx(frac, abs=1e-3)


@pytest.mark.parametrize("asked, wrapped", [(1000, 1000), (-1000, -1000), (3000, -1915.2),
                                            (-3000, 1915.2), (6000, 1084.8), (2457.6, 2457.6)])
def test_nco_wraps_like_the_driver(asked, wrapped):
    assert ft.nco(asked)[0] == pytest.approx(wrapped)


def test_even_zone_negates_only_wrapped_frequencies():
    assert ft.nco(3000, even_zone=True)[0] == pytest.approx(1915.2)
    assert ft.nco(1000, even_zone=True)[0] == pytest.approx(1000)


def test_word_is_48_bit_and_truncated_symmetrically():
    _, w_pos, f_pos = ft.nco(1000)
    _, w_neg, _ = ft.nco(-1000)
    assert w_pos == -w_neg
    assert abs(f_pos - 1000) < ft.FS_DAC / 2**48
    assert ft.nco(1228.8)[1] == 2**46                         # fs/4 is exact


@pytest.mark.parametrize("asked, out", [(1000, 1000), (-1000, 1000), (3000, 1915.2), (6000, 1084.8)])
def test_strongest_tone(asked, out):
    assert ft.strongest_tone(asked) == pytest.approx(out)


def test_sweep_rows_and_linear_range():
    levels = {0.1: -26.0, 0.2: -20.0, 0.4: -14.0, 0.8: -9.5}
    rows = ft.sweep_rows(levels)
    assert rows[1][2] == pytest.approx(-26.0 + 20 * math.log10(2), abs=0.01)
    assert ft.linear_up_to(rows) == 0.4
    assert ft.linear_up_to(ft.sweep_rows({0.1: -26.0, 0.2: -19.98})) == 0.2


def test_simulated_dac_is_linear_then_compresses():
    rows = ft.sweep_rows({g: ft.simulated_level(g) for g in ft.GAINS})
    assert all(abs(r[3]) < 0.05 for r in rows if r[0] <= 0.7)
    assert rows[-1][3] < -1.0
    assert 0.7 <= ft.linear_up_to(rows) <= 0.8


def test_phase_is_steady_only_at_the_same_frequency():
    assert ft.spread_deg(ft.simulated_phases(0.0)) < 1.0
    assert ft.spread_deg(ft.simulated_phases(0.01)) > 45.0


def test_spread_handles_the_wrap_at_180():
    assert ft.spread_deg([179.0, -179.0]) == pytest.approx(1.0, abs=1e-6)


def test_report_warns_when_the_adc_is_near_full_scale():
    assert "warning" not in ft.sweep_report({0.1: -26.0, 0.2: -20.0})
    assert "ADC may be the one clipping" in ft.sweep_report({0.1: -12.0, 0.2: -6.0})


def test_the_warning_can_fire_for_a_clipping_adc():
    # Real samples clipped 12 dB past full scale, mixed to I and Q: the loudest a tone can look.
    t = np.arange(4096)
    x = np.clip(4 * np.cos(2 * np.pi * 300 / 4096 * t + 0.4), -1, 1)
    level = 20 * math.log10(abs(np.mean(x * np.exp(-2j * np.pi * 300 / 4096 * t))))
    assert ft.ADC_NEAR_FULL_DB < level < -3.9


def test_cli(capsys):
    assert ft.main(["--freq", "3000"]) == 0
    assert "the driver sets -1915.2 MHz" in capsys.readouterr().out
    assert ft.main(["--simulate"]) == 0
    out = capsys.readouterr().out
    assert "up to gain 0.80" in out and "spread 0.0 deg" in out


def test_board_defaults_loop_dac_a_into_adc_a(monkeypatch):
    # On the 4x2, transmitter 1 is DAC_A and receiver 3 is ADC_A (module 1's map).
    seen = {}
    def fake(tx, rx, freq):
        seen.update(tx=tx, rx=rx)
        return {g: ft.simulated_level(g) for g in ft.GAINS}
    monkeypatch.setattr(ft, "board_sweep", fake)
    assert ft.main(["--board"]) == 0
    assert seen == {"tx": 1, "rx": 3}
