# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks for your classify() in starter/health.py."""
import pytest
from health import VERDICTS, classify

OK = dict(board_id=166, rev_rcs=1, scratch_ok=True, clock_mhz=246.1, want_mhz=245.76)


@pytest.mark.parametrize(
    "want, change, why",
    [
        ("ok", {}, "0.14 % high is the two reads' own travel time"),
        ("ok", {"clock_mhz": 245.77}, "a quick link"),
        ("ok", {"clock_mhz": 247.6}, "0.75 % high: 15 ms, a busy computer"),
        ("slow-link", {"clock_mhz": 250.7}, "2 % high: 40 ms of extra delay in a 2 s window"),
        ("wrong-clock", {"clock_mhz": 245.9, "want_mhz": 250.0}, "1.6 % low: delay cannot do that"),
        ("wrong-clock", {"clock_mhz": 122.9}, "half"),
        ("wrong-clock", {"clock_mhz": 491.7}, "double"),
        ("wrong-clock", {"clock_mhz": 307.3}, "a quarter too high: no network is that slow"),
        ("no-clock", {"clock_mhz": 0.0}, "the counter never moved"),
        ("no-link", dict(board_id=0, rev_rcs=0, scratch_ok=False, clock_mhz=0.0), "zeros everywhere: the clock reading says nothing"),
        ("no-link", dict(board_id=0xFFFFFFFF, rev_rcs=0xFFFFFFFF, scratch_ok=False, clock_mhz=0.0), "ones everywhere"),
        ("byte-swapped", dict(board_id=2785017856, rev_rcs=16777216, clock_mhz=1207.3), "166 and 1, back to front"),
        ("no-link", dict(board_id=161), "a ZCU208's design answers: this is not your board's file"),
        ("no-link", dict(scratch_ok=False), "right constants, but writes do not stick"),
    ],
)
def test_classify(want, change, why):
    got = classify(**{**OK, **change})
    assert got in VERDICTS, f"{got!r} is not one of {sorted(VERDICTS)}"
    assert got == want, why
