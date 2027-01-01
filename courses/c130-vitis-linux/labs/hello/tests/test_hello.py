# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""hello.c with AMD's own xil_printf and timer library, and the UART arithmetic against AMD's driver."""
import os
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import c130lab  # noqa: E402
import uart_clock  # noqa: E402

SRC = os.environ.get("C130_SRC", "app")


@pytest.fixture(scope="session")
def check():
    exe = c130lab.build(LAB, f"check_{SRC}", [f"{SRC}/fixed.c", "host/hello_host.c"], ("uartps",))
    return lambda *args: c130lab.run(exe, *map(str, args)).stdout.strip()


@pytest.mark.parametrize("value,decimals,text", [
    (33333328, 6, "33.333328"), (33000005, 6, "33.000005"), (7, 3, "0.007"), (1000, 3, "1.000"), (42, 0, "42"),
    (5_000_000_000_000, 6, "5000000.000000"), (18_446_744_073_709_551_615, 9, "18446744073.709551615"),
])
def test_print_fixed(check, value, decimals, text):
    assert check("fixed", value, decimals) == text


def test_what_xil_printf_does(check):
    rows = {line.split(" should be ")[0].strip(): line for line in check("printf").split("\n")}
    good = {k: v.split(" is ")[1].lower() == v.split(" should be ")[1].split(" is ")[0].strip() for k, v in rows.items()}
    assert good['"%08x"'] and good['"%lu"'] and not good['"%.3f MHz"']


def test_the_whole_program():
    exe = c130lab.build(LAB, f"hello_{SRC}", [f"{SRC}/fixed.c", "app/hello.c", "host/hello_run.c"], ("xiltimer",))
    out = c130lab.run(exe).stdout
    assert "exception level 3" in out and "the system counter runs at 33.333328 MHz" in out
    assert "10 s by my clock: 10.000 s" in out


@pytest.mark.parametrize("clock", [33_333_328, 50_000_000, 99_999_985, 100_000_000])
@pytest.mark.parametrize("baud", [9600, 115200])
def test_the_dividers_are_the_drivers_own(check, clock, baud):
    assert check("uart", clock, baud) == "%d %d" % uart_clock.divisors(clock, baud)


def test_the_ratio_names_the_clock():
    cd, bdiv = uart_clock.divisors(100_000_000, 115200)
    assert (cd, bdiv) == (0x7C, 6)      # the values in the psu_init of Real Digital's 4x2 design
    assert uart_clock.actual(150e6, cd, bdiv) / 115200 == pytest.approx(1.5, abs=0.001)
    assert uart_clock.receive(b"Hello World\r\n", 1.0) == b"Hello World\r\n"
    assert uart_clock.receive(b"Hello World\r\n", 1.5) != b"Hello World\r\n"


def test_where_the_edge_is():
    assert uart_clock.receive(uart_clock.LINE, 1.045) == uart_clock.LINE
    assert uart_clock.receive(uart_clock.LINE, 1.055) != uart_clock.LINE
    slow = uart_clock.receive(uart_clock.LINE, 0.94)       # the last data bit is read one bit early
    assert slow == bytes(c | (c & 0x40) << 1 for c in uart_clock.LINE)
