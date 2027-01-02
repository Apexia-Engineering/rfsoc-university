# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Tests for vivado_triage.py on three short logs with known trouble in them."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import vivado_triage as vt  # noqa: E402


def read(name: str) -> vt.Triage:
    return vt.triage((HERE / name).read_text(encoding="utf-8"))


def test_many_warnings_are_not_a_reason_to_stop():
    t = read("clean.log.txt")
    assert not t.stop
    assert t.synth_warnings == 412 and t.count["WARNING"] == 2
    assert t.hidden == {"Synth 8-3331": 100}


def test_a_dropped_clock_stops_the_build():
    t = read("dropped_clock.log.txt")
    assert t.stop
    assert t.count["CRITICAL WARNING"] == 2
    assert t.dropped == ["blinky_4x2.xdc:12", "blinky_4x2.xdc:31"]


def test_one_summary_line_is_not_the_whole_log():
    """A log can hold a cheerful summary line and a critical warning. The script reads every line."""
    text = (HERE / "dropped_clock.log.txt").read_text(encoding="utf-8")
    assert "0 critical warnings" in text and vt.triage(text).stop


def test_failed_timing_stops_the_build():
    t = read("timing_failed.log.txt")
    assert t.timing_failed and t.stop
    assert any(line.startswith("TIMING FAILED") for line in vt.show(t, 3))


def test_windows_paths():
    line = r"CRITICAL WARNING: [Common 17-55] 'set_property' expects at least one object. [C:\work\pins.xdc:7]"
    assert vt.triage(line).dropped == ["pins.xdc:7"]


def test_failed_timing_stops_you_even_if_somebody_lowered_its_severity():
    """set_msg_config can turn a critical warning into an ordinary one. The timing has still failed."""
    line = "WARNING: [Timing 38-282] The design failed to meet the timing requirements. Please see the report.\n"
    t = vt.triage(line)
    assert t.count["CRITICAL WARNING"] == 0 and t.timing_failed and t.stop
