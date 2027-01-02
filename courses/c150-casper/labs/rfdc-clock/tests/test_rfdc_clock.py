# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks the calculator against numbers from CASPER's own files, and against CASPER's own code
when MLIB_DEVEL_PATH points at a clone."""
import importlib.util
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rfdc_clock as rc  # noqa: E402

# What clk_factors.py in mlib_devel returned for these, with its limits for the RFSoC 4x2.
CASPER_SAYS = {
    (122.88, 245.76): (245.76, 8, 4, 1), (122.88, 307.2): (307.2, 10, 4, 1),
    (122.88, 153.6): (153.6, 10, 8, 1), (122.88, 250.0): (253.952, 62, 5, 6),
    (122.88, 409.6): (409.6, 50, 3, 5), (122.88, 333.333): (331.776, 54, 4, 5),
    (122.88, 300.0): (300.373333, 22, 3, 3), (125.0, 245.76): (242.1875, 62, 4, 8)}


@pytest.mark.parametrize("pl,want", CASPER_SAYS)
def test_fabric_clock_is_caspers(pl, want):
    got = rc.fabric_clock(pl, want)
    assert got[1:] == CASPER_SAYS[pl, want][1:]
    assert got[0] == pytest.approx(CASPER_SAYS[pl, want][0], abs=1e-6)


@pytest.mark.skipif("MLIB_DEVEL_PATH" not in os.environ, reason="no clone of mlib_devel")
@pytest.mark.parametrize("pl,want", CASPER_SAYS)
def test_against_the_real_file(pl, want):
    path = Path(os.environ["MLIB_DEVEL_PATH"]) / "jasper_library" / "clk_factors.py"
    spec = importlib.util.spec_from_file_location("clk_factors", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mult, div, div_in, *_ = mod.clk_factors(pl, want, vco_min=800.0, vco_max=1600.0)
    assert rc.fabric_clock(pl, want)[1:] == (mult, div, div_in)


def test_caspers_published_designs_fit():
    """The settings of the tutorials' .fpg files for the 4x2."""
    for iq in (False, True):
        assert rc.check(3932.16, 2, 8, 245.76, 491.52, 122.88, iq, -0.98304 if iq else None) == []
    assert rc.pll(3932.16) == (3, pytest.approx(11796.48))
    assert rc.references(3932.16)[491.52] == 24             # get_pll_config's example has 24 and 3


def test_the_capstone_fits_two_ways():
    assert rc.check(4915.2, 16, 1, 307.2, iq=True, nco=-1.2288) == []
    assert rc.check(4915.2, 16, 2, 153.6, iq=True, nco=-1.2288) == []
    assert rc.pll(4915.2) == (2, pytest.approx(9830.4))


def test_widths_stop_at_512_mhz():
    assert rc.widths(4915.2, 1) == [10, 11, 12]
    assert rc.widths(5000, 1) == [10, 11, 12]               # 5000 / 10 = 500
    assert rc.widths(3932.16, 2)[0] == 4                    # 491.52
    assert rc.widths(4915.2, 2)[0] == 5
    assert rc.widths(4096, 1)[0] == 8                       # 512 exactly is still allowed


def test_each_mistake_has_its_messenger():
    def who(**kw):
        base = dict(fs=4915.2, dec=2, spc=8, user=307.2)
        return [p.who for p in rc.check(**{**base, **kw})]
    assert who() == []
    assert who(user=245.76) == ["CASPER's Python stops the build"]
    assert who(fs=5100.0, user=318.75) == ["the block's window refuses it"]
    assert who(ref=245.76) == ["nobody tells you"]          # in the list, but not on the board
    assert "nobody tells you" in who(fs=4000.0, user=250.0)
    assert who(dec=7, user=87.771)[0] == "the block's window refuses it"


def test_nco_sign_follows_the_zone():
    assert rc.nco_for(1500, 4915.2) == pytest.approx(-1.5)
    assert rc.nco_for(1500, 2000) == pytest.approx(0.5)     # CASPER's quad-tile tutorial: zone 2, +0.5
    assert rc.zone(1500, 4915.2) == 1 and rc.zone(1500, 2000) == 2


def test_mirrored_only_with_the_wrong_sign():
    fs = 3932.16
    assert rc.lands_at(2500, fs, rc.nco_for(2500, fs), 1966.08) == (0.0, False, True)
    d, mirrored, inside = rc.lands_at(2500, fs, -0.98304, 1966.08)
    assert mirrored and inside and 983.04 + d == pytest.approx(fs - 2500)
    up = rc.lands_at(2510, fs, -0.98304, 1966.08)[0]
    assert up == pytest.approx(d - 10)                      # the tone goes up, the reading goes down


def test_ports_of_a_dual_tile():
    assert rc.ports("ADC_D", False) == ["m00_axis_tdata"]
    assert rc.ports("ADC_A", True) == ["m22_axis_tdata", "m23_axis_tdata"]
    assert rc.ports("ADC_C", False) == ["m02_axis_tdata"]


def test_command_line(capsys):
    assert rc.main(["--fs", "3932.16", "--dec", "2", "--spc", "8", "--user", "245.76"]) == 0
    assert "fits" in capsys.readouterr().out
    assert rc.main(["--fs", "4915.2", "--dec", "2", "--spc", "8", "--user", "245.76"]) == 1
