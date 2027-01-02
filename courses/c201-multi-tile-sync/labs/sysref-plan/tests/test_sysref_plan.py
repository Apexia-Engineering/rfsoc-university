# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""201 module 2: the SYSREF rules, on plans whose answers are known."""
import sys
from fractions import Fraction as F
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import sysref_plan as sp  # noqa: E402


def test_pg269_worked_example():
    """PG269 works one example: 3.93216 and 4.9152 GSPS give 61.44 MHz, and 7.68 MHz is legal."""
    assert sp.fgcd(sp.mhz("3932.16") / 16, sp.mhz("4915.2") / 16) == sp.mhz("61.44")
    assert sp.check("7.68", "3932.16", "4915.2") == []


@pytest.mark.parametrize("plan", [
    dict(sysref="7.68", adc="4915.2", pl=("122.88", "307.2"), vco="2457.6"),  # RFSoC 4x2 and ZCU208 base overlay
    dict(sysref="5", adc="4000", pl=("500", "250"), vco="3000"),  # the open MTS designs, ZCU208 and 4x2
    dict(sysref="5", adc="2000", pl=("500", "250"), vco="3000"),  # the open MTS design, ZCU216
])
def test_plans_that_ship(plan):
    assert sp.check(**plan) == []


def test_ten_megahertz_breaks_four_rules():
    bad = sp.check("10", "4915.2", pl=("122.88", "307.2"))
    assert len(bad) == 4
    assert "not below 10" in bad[0] and "30.7200" in bad[1] and "12.2880" in bad[2] and "30.7200" in bad[3]


def test_divides_the_converters_but_not_the_fabric():
    bad = sp.check("7.68", "4915.2", pl=("250",))
    assert len(bad) == 1 and "250 MHz PL clock" in bad[0]


def test_divides_the_sample_rate_but_not_a_sixteenth_of_it():
    """8 MHz at 4000 MSPS is 500 whole sample clocks, and still illegal: the trap of module 2."""
    bad = sp.check("8", "4000", pl=("500",), vco="3000")
    assert len(bad) == 2 and "31.2500" in bad[0] and "62.5000" in bad[1]


def test_both_converters_count():
    """9.6 MHz fits the 4915.2 MSPS DAC and not the 3932.16 MSPS ADC, whichever way round they are."""
    assert sp.check("9.6", "4915.2") == []
    assert len(sp.check("9.6", "3932.16", "4915.2")) == len(sp.check("9.6", "4915.2", "3932.16")) == 1


def test_the_ends_of_the_range():
    """DS926 allows 0.4 MHz itself. PG269 does not allow 10."""
    assert sp.check("0.4", "4000", pl=("500",)) == []
    assert "minimum" in sp.check("0.2", "4000", pl=("500",))[0]


def test_the_clock_chip_needs_a_whole_divider():
    bad = sp.check("7.68", "4915.2", vco="3000")
    assert len(bad) == 1 and "390.6250" in bad[0]


def test_near_miss_is_a_miss():
    """7.68 typed as 7.7 is 0.26 % off, and fails exactly as hard as 10 MHz does."""
    assert sp.check("7.7", "4915.2", pl=("307.2",))


def test_list_contains_only_legal_values():
    got = sp.legal("4915.2", pl=("122.88", "307.2"), vco="2457.6")
    assert sp.mhz("7.68") in got and got == sorted(got, reverse=True)
    for s in got:
        assert F("0.4") <= s < 10 and sp.check(s, "4915.2", pl=("122.88", "307.2"), vco="2457.6") == []


def test_command_line_exit_code():
    assert sp.main([]) == 0
    assert sp.main(["--sysref", "10"]) == 1
