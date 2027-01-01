# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The client against a pretend board that speaks the protocol in UG1433."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import rftool_client as rc  # noqa: E402


@pytest.fixture
def board():
    made = []

    def make(*a, **k):
        b = rc.FakeBoard(*a, **k)
        made.append(b)
        return b

    yield make
    for b in made:
        b.close()


def connect(b):
    return rc.Rftool("127.0.0.1", b.port, timeout=2)


def test_healthy_board(board):
    with connect(board("zcu208")) as t:
        text, good = rc.report(t, "zcu208")
    assert good and text.endswith("all tiles running")
    assert text.count("running") == 9 and "245.76" in text


def test_tile_order_is_dacs_first(board):
    with connect(board(states={"ADC 226": (6, 0)})) as t:
        got = {x["tile"]: x["state"] for x in rc.tiles(t.send("GetIPStatus"))}
    assert list(got)[0] == "DAC 228" and list(got)[4] == "ADC 224"
    assert [k for k, v in got.items() if v != 15] == ["ADC 226"]


def test_no_clock_is_reported(board):
    with connect(board(states={"ADC 224": (6, 0)})) as t:
        text, good = rc.report(t, "zcu208")
    assert not good
    assert "ADC 224   state  6  waiting for a clock or for its PLL;  PLL NOT locked" in text
    assert text.endswith("not running")


def test_a_bypassed_pll_is_not_a_fault(board):
    # AMD's second clock setting for the ZCU216 runs one PLL for each kind and hands its output to the others.
    with connect(board(states={"ADC 225": (15, 0), "DAC 229": (14, 0)})) as t:
        text, good = rc.report(t, "zcu208")
    assert "ADC 225   state 15  running;  PLL not in use" in text
    assert "DAC 229   state 14  waiting for the stream clock and reset;  PLL NOT locked" in text and not good
    with connect(board(states={"ADC 225": (15, 0)})) as t:
        assert rc.report(t, "zcu208")[1]


def test_lock_status_uses_the_drivers_codes(board):
    with connect(board(states={"ADC 226": (6, 0)})) as t:
        assert t.send("GetPLLLockStatus 0 2") == ["0", "2", "1"]
        assert t.send("GetPLLLockStatus 1 2") == ["1", "2", "2"]


def test_wrong_board_id_is_an_error(board):
    with connect(board("zcu216")) as t, pytest.raises(rc.RftoolError, match="wrong board"):
        rc.report(t, "zcu208")


def test_board_ids_are_the_ones_in_ug1433():
    assert rc.BOARD_ID == {"zcu216": 3, "zcu208": 4}


def test_error_lines_raise(board):
    with connect(board()) as t:
        with pytest.raises(rc.RftoolError, match="Invalid Command"):
            t.send("Hello")
        with pytest.raises(rc.RftoolError, match="Invalid Number"):
            t.send("GetExtParentClkConfig")
        assert t.send("Version") == ["pretend-board"]      # still usable afterwards


def test_short_answer_is_refused():
    with pytest.raises(rc.RftoolError, match="expected 41"):
        rc.tiles(["1"] * 40)


@pytest.mark.parametrize("state,word", [(0, "supplies"), (4, "settling"), (6, "clock"), (10, "clock"),
                                        (11, "calibrating"), (13, "common mode"), (14, "stream"), (15, "running"),
                                        (16, "not a state")])
def test_states(state, word):
    assert word in rc.explain(state)


def test_command_line(capsys):
    assert rc.main(["--fake", "zcu216"]) == 0
    assert capsys.readouterr().out.startswith("PRETEND BOARD")
    assert rc.main(["--fake", "zcu216", "--send", "Nope"]) == 1


def test_no_board_says_so(capsys):
    assert rc.main(["--ip", "127.0.0.1", "--board", "zcu208"]) == 1
    assert "cannot talk to" in capsys.readouterr().out
