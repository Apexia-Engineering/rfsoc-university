# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks on the module 5 clock-plan checker: the 4x2 plan passes, broken plans fail."""
import dataclasses
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import clock_plan as cp  # noqa: E402


def test_the_4x2_plan_passes():
    assert cp.check(cp.Plan()) == []


def test_the_chain_multiplies_out():
    p = cp.Plan()
    assert p.lmk_vco / p.lmk_out == pytest.approx(10)
    assert p.lmx_vco / p.tile_ref == pytest.approx(16)
    assert p.tile_ref * 20 / 2 == pytest.approx(p.fs)          # the tile PLL from module 3
    assert p.tile_ref / p.sysref == pytest.approx(64)


@pytest.mark.parametrize("change, words", [
    (dict(sysref=7.0), "SYSREF"),                                # no longer divides the clocks
    (dict(lmk_vco=2900.0), "LMK04828 VCO"),                      # outside VCO0
    (dict(lmx_vco=16000.0), "LMX2594 VCO"),
    (dict(tile_ref=500.0), "LMX output divider"),
    (dict(fabric=300.0), "fabric clock"),
    (dict(fs=4000.0, tile_ref=320.0), "tile PLL"),              # M = 2 would divide, but its VCO is too slow
    (dict(tile_ref=983.04), "tile PLL"),                         # N would be 10, and 13 is the smallest
    (dict(fs=7000.0), "tile PLL"),                               # even M = 2 needs a VCO that is too fast
])
def test_broken_plans_fail(change, words):
    problems = cp.check(dataclasses.replace(cp.Plan(), **change))
    assert any(words in m for m in problems), problems


@pytest.mark.parametrize("jitter, fin, snr", [(100, 2000, 58.0), (50, 2000, 64.0), (100, 1000, 64.0)])
def test_jitter_snr(jitter, fin, snr):
    assert cp.jitter_snr_db(jitter, fin) == pytest.approx(snr, abs=0.05)


def test_cli(capsys):
    assert cp.main([]) == 0
    assert "plan OK" in capsys.readouterr().out
    assert cp.main(["--jitter", "100", "--fin", "2000"]) == 0
    assert "limits SNR to 58.0 dB" in capsys.readouterr().out
