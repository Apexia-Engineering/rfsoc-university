# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The rates are right, illegal plans are refused, and each wrong setting is found."""
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import alias_demo as ad  # noqa: E402
import chain_plan as cp  # noqa: E402


def read(name):
    return cp.read_tcl((LAB / "examples" / name).read_text(encoding="utf-8"))


def test_capstone_rates():
    p = cp.Plan()
    assert p.rate == pytest.approx(307.2) and p.clock == pytest.approx(307.2)
    assert p.band == pytest.approx((1105.92, 1351.68)) and p.problems() == []


def test_samples_per_clock_divide_the_clock():
    """The exercise in module 3: decimate by 4, two samples per clock."""
    assert cp.Plan(decim=4, spc=2).clock == pytest.approx(614.4)


def test_fabric_example_rates():
    """The 625 MSPS chain in module 5: 312.5 after decimating by 2, 156.25 after 4."""
    assert cp.Plan(fs=625, decim=1, then=2, part="none").rate / 2 == 312.5
    assert cp.Plan(fs=625, decim=1, then=4, part="none").rate / 4 == 156.25


def test_zcu216_needs_another_plan():
    assert "outside" in cp.Plan(part="XCZU49DR").problems()[0]
    p = cp.Plan(fs=2457.6, decim=8, part="XCZU49DR")
    assert p.rate == pytest.approx(307.2)
    # Same output rate, but the same NCO now puts the band across the edge of zone 1.
    assert any("Nyquist zone" in q for q in p.problems())
    assert cp.Plan(fs=2457.6, decim=8, nco=614.4, part="XCZU49DR").problems() == []


def test_illegal_decimation():
    assert "cannot decimate by 7" in cp.Plan(decim=7).problems()[0]


def test_good_tcl_matches():
    assert cp.compare(cp.Plan(), read("capstone.tcl")) == []


def test_each_mistake_is_found():
    found = cp.compare(cp.Plan(), read("exported.tcl"))
    assert len(found) == 4                        # the decimation mistake shows up in two properties
    for name in ("ADC_Slice22_Enable", "ADC_Decimation_Mode22", "ADC_Data_Width22", "ADC_NCO_Freq22"):
        assert any(name in f for f in found), name


def test_a_decimator_without_a_filter_folds_everything_in():
    """The evidence in module 3: two lines at full level, and both gone once there is a filter."""
    p = cp.Plan()
    assert ad.images(p, ad.TONE) == pytest.approx([1121.6, 1336.0])
    for mhz in ad.images(p, ad.TONE):
        f, bare = ad.level(ad.chain(p, ad.TONE, False), p, mhz)
        assert abs(f - mhz) < 0.1 and -13.5 < bare < -12.0       # half of -6 dBFS, less scalloping
        assert ad.level(ad.chain(p, ad.TONE, True), p, mhz)[1] < bare - 89


def test_tcl_reader_takes_both_styles():
    assert cp.read_tcl("set_property CONFIG.NUM_MI {3} $x") == {"NUM_MI": "3"}
    assert cp.read_tcl("  CONFIG.ADC0_Refclk_Freq {491.520} \\\n CONFIG.ADC0_PLL_Enable {true}") == {
        "ADC0_Refclk_Freq": "491.520", "ADC0_PLL_Enable": "true"}
