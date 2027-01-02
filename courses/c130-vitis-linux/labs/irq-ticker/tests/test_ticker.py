# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""ticker.c with AMD's XTtcPs driver, against a model of the timer, its interrupt line and the processor."""
import os
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import c130lab  # noqa: E402
import show  # noqa: E402

SRC = os.environ.get("C130_SRC", "app")
SUCCESS, NOT_FOUND, INVALID = 0, 2, 15   # xstatus.h
STORM = 95                               # ttc_model.h


def call(*args):
    return c130lab.run(show.host(SRC), *map(str, args))


def run(hz, ms):
    r = call("run", hz, ms)
    assert r.returncode == 0, r.stdout + r.stderr
    return tuple(map(int, r.stdout.split()))


def test_open():
    assert int(call("open", 0xFF110000).stdout) == SUCCESS
    assert int(call("open", 0xFF120000).stdout) == NOT_FOUND


def test_open_after_a_program_that_left_the_timer_running(monkeypatch):
    monkeypatch.setenv("C130_TTC_RUNNING", "1")
    assert int(call("open", 0xFF110000).stdout) == SUCCESS


@pytest.mark.parametrize("hz,status", [(1, SUCCESS), (1000, SUCCESS), (20_000_000, SUCCESS), (50_000_000, INVALID)])
def test_start_refuses_what_the_timer_cannot_do(hz, status):
    assert int(call("start", hz).stdout) == status


@pytest.mark.parametrize("hz,ms,ticks", [(1000, 100, 100), (10000, 100, 1000), (100, 1000, 100)])
def test_ticks(hz, ms, ticks):
    counted, expired, calls, _ = run(hz, ms)
    assert abs(counted - ticks) <= 1
    assert calls == counted == expired


def test_the_cost_adds_up():
    _, _, _, alone = run(1, 100)
    _, _, _, busy = run(100_000, 100)
    assert busy / alone == pytest.approx(1 - 100_000 * 2e-6, abs=0.01)   # 2 us each, 100000 times a second


def test_a_wrong_clock_is_a_plain_factor(monkeypatch):
    monkeypatch.setenv("C130_TTC_HZ", "33333328")
    counted, *_ = run(1000, 300)
    assert counted in (99, 100, 101)     # a third of 300: every tick is 3 ms long


def test_the_board_program():
    r = c130lab.run(show.board(SRC))
    assert r.returncode == 0, r.stderr
    gone = re.findall(r"(\d+) Hz: (\d+) ticks in 100 ms, ([\d.]+) %", r.stdout)
    assert [int(hz) for hz, _, _ in gone] == [1000, 10000, 100000]
    assert [int(n) for _, n, _ in gone] == pytest.approx([100, 1000, 10000], abs=1), "the count starts at 0 with every start"
    assert float(gone[2][2]) == pytest.approx(20, abs=1)
