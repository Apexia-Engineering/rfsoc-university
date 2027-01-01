# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The log reader on the captured logs, and the serial line model against hand-worked bits."""
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
import baud  # noqa: E402
import bootlog as bl  # noqa: E402


def lines(name):
    return (LAB / "logs" / f"{name}.txt").read_text().splitlines()


@pytest.mark.parametrize("name,stage", [
    ("good", "user space"), ("no-console", "init"), ("no-root", "kernel"),
    ("no-pmufw", "TF-A"), ("firmware-stages", "U-Boot"),
])
def test_last_stage(name, stage):
    assert bl.STAGES[bl.stage_reached(lines(name))][0] == stage


@pytest.mark.parametrize("name,word", [
    ("no-console", "initial console"), ("no-root", "Unable to mount root"), ("no-pmufw", "Platform Management"),
])
def test_the_line_that_matters_is_serious(name, word):
    assert any(word in ln for ln, _ in bl.sort_lines(lines(name))["serious"])


def test_the_good_log_is_full_of_frightening_lines_that_do_not_matter():
    kinds = bl.sort_lines(lines("good"))
    assert len(kinds["harmless"]) >= 10 and not kinds["unknown"]
    # One driver never got its clock. It is the UART nobody uses, so the boot is still good.
    assert all("ff010000.serial" in ln for ln, _ in kinds["serious"])


def test_silence_and_garbage_are_told_apart():
    assert bl.report("").startswith("NOTHING")
    got, _ = baud.receive(b"U-Boot 2026.01\r\n" * 4, 115200, 230400)
    assert bl.report(got.decode("latin-1")).startswith("GARBAGE")


def test_right_speed_is_exact():
    every = bytes(range(256))
    assert baud.receive(every, 115200, 115200) == (every, 0)


def test_half_speed_by_hand():
    # 0x00 is nine low bit times, then high. A half-speed receiver samples at 1, 3, 5, 7 and 9 bit
    # times: the start bit and three data bits are low, and from 9 on it sees the stop bit and idle.
    assert baud.receive(b"\x00", 2.0, 1.0)[0] == b"\xf8"


def test_wrong_speed_changes_the_number_of_bytes():
    sent = baud.TEXT.encode()
    assert len(baud.receive(sent, 115200, 9600)[0]) < len(sent) / 4
    assert len(baud.receive(sent, 115200, 921600)[0]) > len(sent) * 2


def test_tolerance_is_a_few_percent():
    assert 0.035 < baud.tolerance(bytes(range(1, 255))) < 0.053   # never better than 0.5 / 9.5
