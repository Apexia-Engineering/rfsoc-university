# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fakehw as fh  # noqa: E402
from tone_level import ToneLevel  # noqa: E402

BASE = 0xB011_0000


@pytest.fixture
def tone():
    m = fh.Machine()
    m.bus.attach(BASE, 0x1000, fh.RegBlock({0x0: 0, 0x4: 0}))
    return ToneLevel({"phys_addr": BASE, "addr_range": 0x1000, "device": m.bus})


def test_level_round_trip(tone):
    assert tone.dbfs == -math.inf
    tone.dbfs = -12
    assert tone.read(0x4) == 8231 << 16 | 8231
    assert tone.dbfs == pytest.approx(-12, abs=0.001)


def test_full_scale_does_not_wrap(tone):
    tone.dbfs = 0
    assert tone.read(0x4) == 0x7FFF7FFF


@pytest.mark.parametrize("bad", [3, -120])
def test_a_refused_level_changes_nothing(tone, bad):
    tone.dbfs = -6
    before = tone.read(0x4)
    with pytest.raises(ValueError):
        tone.dbfs = bad
    assert tone.read(0x4) == before


def test_it_is_off_after_the_with_block_even_after_an_error(tone):
    with pytest.raises(RuntimeError), tone:
        tone.dbfs = -6
        raise RuntimeError("something else went wrong")
    assert tone.read(0x0) == 0 and tone.dbfs == -math.inf
