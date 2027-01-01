# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The application's rf.c, AMD's driver, and a converter that can be in trouble."""
import os
import re
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import c130lab  # noqa: E402
import show  # noqa: E402

STEP_MHZ = 4915.2 / 2**48   # one step of the NCO's frequency word


@pytest.fixture(scope="session")
def rf():
    exe = show.program(os.environ.get("C130_SRC", "app"))
    return lambda *args: c130lab.run(exe, *map(str, args))


def number(pattern: str, text: str) -> float:
    found = re.search(pattern + r"\s*([-+]?[0-9.]+)", text)
    assert found, f"no '{pattern}' in:\n{text}"
    return float(found[1])


def test_healthy_tiles_are_ready(rf):
    r = rf("status")
    assert r.returncode == 0, r.stdout


@pytest.mark.parametrize("trouble,state", [("no-clock", 6), ("no-lock", 7), ("reset", 14), ("off", 1)])
def test_a_stuck_tile_is_not_ready(rf, trouble, state):
    r = rf("status", trouble)
    assert f"ADC tile 2: state {state}," in r.stdout
    assert r.returncode == 1, f"rf_ready said yes to a tile in state {state}"


def test_a_tile_that_is_not_there_is_not_found(rf):
    assert "not found" in rf("missing").stdout, "rf_ready reports what was on the stack: set the structure to zero first"


@pytest.mark.parametrize("kind,mhz,mixer", [
    ("adc", 1300, -1300), ("dac", 1300, 1300),           # first zone: an ADC mixes down, a DAC up
    ("adc", 3500, 1415.2), ("dac", 3500, -1415.2),       # second zone: mirrored, so the sign turns
    ("adc", 1234.567, -1234.567), ("dac", 6000, 1084.8),
])
def test_the_mixer_really_runs_there(rf, kind, mhz, mixer):
    r = rf("tune", kind, mhz)
    assert "rf_tune: ok" in r.stdout
    assert number("the mixer runs at", r.stdout) == pytest.approx(mixer, abs=2 * STEP_MHZ)
    assert number("got", r.stdout) == pytest.approx(mhz, abs=2 * STEP_MHZ)


def test_what_comes_back_was_read_and_not_repeated(rf):
    """1300 MHz is no whole number of steps, so an honest readback is 6 microhertz below it."""
    out = rf("tune", "dac", 1300).stdout
    assert number("got", out) != 1300, "this is the request, and not what the registers hold"
    assert number("got", out) == pytest.approx(number("the mixer runs at", out), abs=1e-12)


def test_a_tile_that_is_off_cannot_be_tuned(rf):
    assert "not running" in rf("tune", "dac", 1300, "off").stdout


# The rest pins down what AMD's driver does by itself, because the lesson says so.
def test_the_driver_says_success_to_a_tile_that_is_off(rf):
    out = rf("naive", "dac", 1300, "off").stdout
    assert "SetMixerSettings returned 0" in out
    assert number("GetMixerSettings says", out) == pytest.approx(1300, abs=1e-9)
    assert number("the mixer runs at", out) == 0


def test_without_an_event_the_mixer_keeps_its_old_value(rf):
    assert number("the mixer runs at", rf("naive", "adc", 1300).stdout) == 0


def test_zone_set_too_late_shows_in_the_readback(rf):
    out = rf("late-zone", 3500).stdout
    assert "Readback -6330.4 MHz, the mixer runs at +1415.2 MHz" in out


def test_a_float_costs_the_ninth_digit(rf):
    assert number("got", rf("float", 1234.567).stdout) == pytest.approx(1234.5670166, abs=1e-7)


def test_the_board_program_compiles():
    c130lab.compile_only(LAB, "app/main.c", ("rfdc",))
