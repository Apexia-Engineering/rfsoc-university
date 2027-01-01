# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Edges and slack against the cases AMD documents, and the timed simulation against the slack."""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import slack  # noqa: E402
import sweep  # noqa: E402


@pytest.mark.parametrize(("args", "want"), [
    ((6, 4), (2, 0)),                                            # UG906, setup and hold relationships
    ((4, 4, 0.3), (0.3, -3.7)),                                  # UG903, a clock shifted by +0.3 ns
    ((4, 4, 0.3, 2), (4.3, 0.3)),                                #        and its multicycle of 2
    ((10, 10, 0, 5), (50, 40)),                                  # UG903, setup 5 and nothing for hold
    ((10, 10, 0, 5, 4), (50, 0)),                                #        setup 5, hold 4
    ((12, 4, 0, 3), (12, 8)),                                    # UG903, slow to fast by 3
    ((12, 4, 0, 3, 2, "end", "end"), (12, 0)),                   #        hold counted on the capture clock
    ((4, 12, 0, 3, 2, "start", "start"), (12, 0)),               # UG903, fast to slow by 3
])
def test_edges_as_documented(args, want):
    assert slack.edges(*args) == pytest.approx(want)


def test_unrelated_clocks_give_absurd_requirements():
    """100 MHz to 307.2 MHz typed as 3.255 ns: edges only 5 ps apart are found and timed."""
    assert slack.edges(10, 3.255)[0] == pytest.approx(0.005)


def test_pessimism_removal_as_documented():
    """UG906's hold example: 2.581 - 2.133 - 0.147 = 0.301 ns of skew."""
    c = slack.Corner("fast", (2.133, 9), (0, 2.581), (1.0, 1.147), (1.0, 1.0), 0, 0)
    assert hold_skew(c) == pytest.approx(0.301)


def hold_skew(c: slack.Corner) -> float:
    return c.data[0] - slack.hold_slack(c, 0.0, 0.0)


def test_worked_example():
    both = slack.LONG + slack.SHORT
    wns, whs = slack.worst(both, 3.255, 0.0, 0.035)
    assert (wns, whs) == (pytest.approx(0.300), pytest.approx(0.030))
    # The long path sets the setup slack at the slow corner, the short path the hold slack at the fast one.
    assert slack.setup_slack(slack.LONG[0], 3.255, 0.035) == pytest.approx(wns)
    assert slack.hold_slack(slack.SHORT[1], 0.0, 0.0) == pytest.approx(whs)
    # A slower clock moves setup by exactly the change in period, and hold by nothing.
    wns2, whs2 = slack.worst(both, 4.255, 0.0, 0.035)
    assert (wns2 - wns, whs2 - whs) == (pytest.approx(1.0), pytest.approx(0.0))
    # Extra data delay helps hold and costs setup, one for one.
    slower = [replace(c, data=(c.data[0] + 0.1, c.data[1] + 0.1)) for c in both]
    wns3, whs3 = slack.worst(slower, 3.255, 0.0, 0.035)
    assert (wns3 - wns, whs3 - whs) == (pytest.approx(-0.1), pytest.approx(0.1))


@pytest.mark.parametrize("period", [2.86, 2.88, 3.255, 100.0])
def test_simulation_agrees_with_setup_slack(period):
    data, skew = sweep.PATHS["slow path"]
    bad = sweep.wrong_bits(period, data, skew)
    assert (bad == 0) == (sweep.setup_slack(period, data, skew) >= 0), bad


@pytest.mark.parametrize("period", [3.255, 1000.0])
def test_no_clock_is_slow_enough_for_a_hold_violation(period):
    data, skew = sweep.PATHS["fast path"]
    assert sweep.hold_slack(data, skew) < 0
    assert sweep.wrong_bits(period, data, skew) > 40
    assert sweep.wrong_bits(period, data + 0.10, skew) == 0      # more delay is the cure
