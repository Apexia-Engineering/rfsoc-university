# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The ordering faults: the algebra matches the arithmetic, and each fault is told from the others."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rfsocu_capture import samples as s  # noqa: E402

N = 4096


@pytest.mark.parametrize("offset", [0.05, 0.13, 0.2, -0.31])
@pytest.mark.parametrize("fault", list(s.FAULTS))
def test_lines_land_where_the_algebra_says(fault, offset):
    offset = round(offset * N) / N
    y = s.break_it(s.tone(offset, N, noise_db=-90), fault)
    for f, want in s.expected(fault, offset).items():
        if want > -40:
            assert s.level_at(y, f) == pytest.approx(want, abs=0.1)


@pytest.mark.parametrize("fault", list(s.FAULTS))
def test_each_fault_is_named(fault):
    assert s.diagnose(s.break_it(s.tone(0.13, N), fault), 0.13) == [fault]


def test_pair_swap_looks_healthy_near_the_centre():
    """The reason to test with a tone well away from the centre."""
    off = 8 / N
    y = s.break_it(s.tone(off, N, noise_db=-90), "pair-swap")
    assert s.level_at(y, off) > -0.01 and -39 < s.level_at(y, off + 0.5) < -38


def test_a_whole_record_has_no_breaks():
    assert s.phase_breaks(s.tone(0.1234, 20000, noise_db=-40)) == []


def test_lost_beats_show_as_phase_jumps():
    off, x = 0.0671, s.tone(0.0671, 20000, noise_db=-40)
    cut = np.concatenate([x[:7000], x[7004:12000], x[12012:]])       # one beat, then three
    got = s.phase_breaks(cut)
    assert [abs(a - b) < 20 for (a, _), b in zip(got, (7000, 11996))] == [True, True]
    for (_, jump), lost in zip(got, (4, 12)):
        want = np.angle(np.exp(2j * np.pi * off * lost))
        assert jump == pytest.approx(want, abs=0.15)
