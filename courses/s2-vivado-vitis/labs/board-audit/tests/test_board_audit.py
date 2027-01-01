# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Tests for board_audit.py on a tiny invented board."""
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path.insert(0, str(HERE.parent))
import board_audit as ba  # noqa: E402

BOARD = ba.read_board(HERE / "example_board" / "board.xml")


def test_reads_the_board():
    assert BOARD.board_part == "example.org:demo:part0:1.2"
    assert str(BOARD.part) == "xczu48dr-ffvg1517-2-e"
    assert BOARD.interfaces == ["led_2bits"]
    assert BOARD.pins == [("LED_0", "A1", "LVCMOS18"), ("LED_1", "A2", "LVCMOS18")]


def test_both_spellings_of_a_part_agree():
    assert ba.parse_silicon("XCZU48DR-2FFVG1517E") == ba.parse_vivado_part("xczu48dr-ffvg1517-2-e")
    assert ba.parse_silicon("XCZU49DR-2FFVF1760E") == ba.parse_vivado_part("xczu49dr-ffvf1760-2-e")


@pytest.mark.parametrize(
    ("silicon", "word"),
    [
        ("XCZU48DR-1FFVG1517E", "SPEED GRADE"),
        ("XCZU49DR-2FFVG1517E", "DEVICE"),
        ("XCZU48DR-2FSVG1517E", "PACKAGE"),
        ("XCZU48DR-2FFVG1517I", "TEMPERATURE"),
    ],
)
def test_each_difference_is_named(silicon, word):
    diffs = ba.compare(BOARD.part, ba.parse_silicon(silicon))
    assert len(diffs) == 1 and word in diffs[0]


def test_two_lids_on_one_pinout_are_told_apart_from_another_pinout():
    """ffvg1517 and fsvg1517 share a footprint (AMD DS889), ffve1156 does not."""
    lid = ba.compare(BOARD.part, ba.parse_silicon("XCZU48DR-2FSVG1517E"))[0]
    other = ba.compare(BOARD.part, ba.parse_silicon("XCZU48DR-2FFVE1156E"))[0]
    assert "share one pinout" in lid and "will not match" in other


def test_same_part_has_nothing_to_say():
    assert ba.compare(BOARD.part, ba.parse_silicon("XCZU48DR-2FFVG1517E")) == []


def test_nonsense_is_refused():
    with pytest.raises(ValueError):
        ba.parse_silicon("RFSoC 4x2")


def test_a_folder_works_as_well_as_the_file_in_it():
    folder = subprocess.run([sys.executable, str(LAB / "board_audit.py"), str(LAB / "tests/example_board")],
                            capture_output=True, text=True, check=False)
    one_file = subprocess.run([sys.executable, str(LAB / "board_audit.py"), str(LAB / "tests/example_board/board.xml")],
                              capture_output=True, text=True, check=False)
    assert folder.returncode == 0 and folder.stdout == one_file.stdout


def test_a_wrong_path_is_named(tmp_path):
    r = subprocess.run([sys.executable, str(LAB / "board_audit.py"), str(tmp_path)], capture_output=True, text=True, check=False)
    assert r.returncode == 1 and "no board.xml" in r.stdout
