# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Each example must be stopped for its own reason, and the clean one must not be."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import signoff  # noqa: E402


def verdict(name: str, board: str = "") -> list[tuple[str, str]]:
    return signoff.judge(signoff.read((LAB / "examples" / f"{name}.txt").read_text()), board)


def test_clean_build_is_not_stopped():
    assert [level for level, _ in verdict("clean")] == ["LOOK"]


@pytest.mark.parametrize(("name", "words"), [
    ("hold", "no clock is slow enough"), ("setup", "in the lab only"), ("no-clock", "WNS does not cover them"),
    ("slow-clock", "timed for a slower clock"), ("crossing", "critical clock crossings"), ("pulse-width", "pulse width"),
    ("bus-skew", "bus skew limit missed"),
])
def test_each_trouble_is_stopped(name, words):
    assert any(level == "STOP" and words in why for level, why in verdict(name)), verdict(name)


def test_wrong_speed_grade():
    assert any("speed grade" in why for _, why in verdict("clean", "xczu48dr-ffvg1517-1-e"))
    assert not any("speed grade" in why for _, why in verdict("clean", "xczu48dr-ffvg1517-2-e"))
