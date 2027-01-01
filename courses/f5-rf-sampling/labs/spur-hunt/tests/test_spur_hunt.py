# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks on the spur hunt: positions against hand-worked values, then every line's behaviour."""
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(LAB.parent))
import rfs  # noqa: E402
import spur_hunt as sh  # noqa: E402


def test_positions_of_a_1500_mhz_tone():
    # The worked table in module 5.
    pos = {name: p for name, _, _, p in sh.spur_positions(1500.0)}
    assert pos["HD2"] == pytest.approx(1915.2)
    assert pos["HD3"] == pytest.approx(415.2)
    assert pos["gain or time spur, f - 1 fs/8"] == pytest.approx(885.6)
    assert pos["gain or time spur, f + 1 fs/8"] == pytest.approx(2114.4)
    assert pos["gain or time spur, f - 2 fs/8"] == pytest.approx(271.2)
    assert pos["gain or time spur, f + 4 fs/8"] == pytest.approx(957.6)
    assert pos["offset spur, 2 fs/8"] == pytest.approx(1228.8)


def test_positions_of_a_tone_in_the_second_zone():
    pos = {name: p for name, _, _, p in sh.spur_positions(3500.0)}
    assert pos["HD2"] == pytest.approx(7000 - 4915.2)
    assert pos["HD3"] == pytest.approx(10500 - 2 * 4915.2)
    assert pos["gain or time spur, f + 4 fs/8"] == pytest.approx(1042.4)


def test_the_half_rate_spur_is_the_mirror_of_the_tone():
    # f + fs/2 folds to fs/2 - f: the tone's reflection about fs/4, where the base overlay's NCO sits.
    for f in (300.0, 1100.0, 2000.0):
        pos = {name: p for name, _, _, p in sh.spur_positions(f)}
        assert pos["gain or time spur, f + 4 fs/8"] - rfs.FS / 4 == pytest.approx(rfs.FS / 4 - f)


@pytest.fixture(scope="module")
def rows():
    return sh.hunt()


def test_every_line_is_named_and_followed(rows):
    assert len(rows) >= 12
    assert all(r.answer for r in rows)
    assert all(r.moves is not None for r in rows)


def test_lines_behave_as_their_names_say(rows):
    seen = set()
    for r in rows:
        kind = r.answer.split(",")[0]
        seen.add(kind)
        if kind == "the tone itself":
            assert r.moves == 10 and r.drops == pytest.approx(-5, abs=0.2)
        elif kind == "HD2":
            assert abs(r.moves) == 20 and r.drops == pytest.approx(-10, abs=1)
        elif kind == "HD3":
            assert abs(r.moves) == 30 and r.drops == pytest.approx(-15, abs=2)
        elif kind == "gain or time spur":
            assert abs(r.moves) == 10 and not r.tone_off
        elif kind == "offset spur":
            assert r.moves == 0 and r.tone_off
            assert r.at_fs2 == pytest.approx(r.mhz * sh.FS2 / rfs.FS, abs=0.2)
        elif kind == "from outside the converter":
            assert r.moves == 0 and r.tone_off
            assert r.at_fs2 != pytest.approx(r.mhz * sh.FS2 / rfs.FS, abs=5)
    assert seen == {"the tone itself", "HD2", "HD3", "gain or time spur", "offset spur", "from outside the converter"}


def test_cli(capsys):
    assert sh.main(["--where", "1500"]) == 0
    assert "957.6 MHz" in capsys.readouterr().out
