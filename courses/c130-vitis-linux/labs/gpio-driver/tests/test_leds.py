# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""leds.c with AMD's XGpio driver, against a model of course 120's gpio_blinky design."""
import os
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import c130lab  # noqa: E402
import show  # noqa: E402

SRC = os.environ.get("C130_SRC", "app")
SUCCESS, FAILURE, NOT_FOUND = 0, 1, 2   # XST_SUCCESS, XST_FAILURE and XST_DEVICE_NOT_FOUND in xstatus.h
NOBODY, ASSERT = 97, 99                 # bus.h


def call(*args):
    return c130lab.run(show.host(SRC), *map(str, args))


@pytest.mark.parametrize("base,status", [
    (0xA0000000, SUCCESS),
    (0xA0020000, NOT_FOUND),   # the design has no GPIO here
    (0xA0010000, FAILURE),     # a GPIO with one channel: reading channel 2 would assert later
    (1, NOT_FOUND),            # an old program that still passes a device number
])
def test_open_says_what_is_wrong(base, status):
    assert int(call("open", base).stdout) == status


@pytest.mark.parametrize("pattern,brightness,register", [(0xE, 255, 0x0FF0E), (0x1, 0, 0x1), (0x1E, 255, 0x0FF0E), (0x1, 256, 0x1)])
def test_fields_stay_apart(pattern, brightness, register):
    lines = call("show", pattern, brightness).stdout.split("\n")
    assert int(lines[-2], 16) == register
    assert sum("write" in line for line in lines) == 1   # one write, so the LEDs never show a half-changed value


def test_reading():
    assert call("ms", 1234).stdout.split() == ["1234", "5"]


@pytest.mark.parametrize("a,b,ms", [(1000, 2000, 1000), (0, 0xFFFFFF, 0xFFFFFF), (0xFFFF00, 0x000100, 512), (7, 7, 0)])
def test_elapsed_survives_the_wrap(a, b, ms):
    assert int(call("elapsed", a, b).stdout) == ms


def test_the_board_program_finds_the_short_usleep():
    out = c130lab.run(show.board(SRC)).stdout
    ms = {name: int(n) for name, n in re.findall(r"(\w+)\(\d+\)\s*: the PL counted (\d+) ms", out)}
    assert ms["sleep"] in (1000, 1001) and ms["msleep"] in (999, 1000, 1001)
    assert ms["usleep"] in (990, 991)    # AMD's usleep drops the .33 of 33.33 counts per microsecond
    assert out.rstrip().endswith("done")


def test_what_the_two_hangs_look_like(monkeypatch):
    r = call("careless", 0xA0020000)          # never opened: the driver asserts
    assert r.returncode == ASSERT and "xgpio.c" in r.stderr
    monkeypatch.setenv("C130_NO_CLOCK", "1")  # the PL is there and the block does not answer
    r = c130lab.run(show.board(SRC))
    assert r.returncode == NOBODY and r.stdout.rstrip().endswith("held in reset")


def test_an_empty_pl_is_noticed_in_time(monkeypatch):
    monkeypatch.setenv("C130_NO_PL", "1")
    r = c130lab.run(show.board(SRC))
    assert r.returncode == 1 and "load the bitstream first" in r.stdout
