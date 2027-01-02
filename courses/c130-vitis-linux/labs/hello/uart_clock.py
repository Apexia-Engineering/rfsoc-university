#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""From the clock the software was told about to the speed on the wire, and back again.

    python3 uart_clock.py --told 100 --real 100        everything as it should be
    python3 uart_clock.py --told 100 --real 150        the chip runs 1.5 times as fast as the software thinks
    python3 uart_clock.py --readable-at 172800         the text was readable at this speed: which clock is it?
    python3 uart_clock.py --edge                       how far off the speed may be before text goes wrong

The PS UART divides its reference clock twice (AMD UG1085): baud = clock / (CD x (BDIV + 1)). The driver
tries every BDIV from 4 to 254 and keeps the pair with the smallest error. divisors() does the same.
"""
from __future__ import annotations

import argparse

COMMON = {"33.333 MHz crystal taken for 50 MHz": 2 / 3, "50 MHz crystal taken for 33.333 MHz": 1.5,
          "the clock is half of what the software was told": 0.5, "the clock is twice what the software was told": 2.0}

LINE = b"module 2: hello from the A53"


def divisors(clock_hz: int, baud: int) -> tuple[int, int]:
    """CD and BDIV as AMD's XUartPs_SetBaudRate chooses them, integer arithmetic included."""
    best, pick = None, (0, 0)
    for bdiv in range(4, 255):
        cd = clock_hz // (baud * (bdiv + 1))
        if cd == 0:
            break
        error = abs(baud - clock_hz // (cd * (bdiv + 1)))
        if best is None or error < best:
            best, pick = error, (cd, bdiv)
    return pick


def actual(clock_hz: float, cd: int, bdiv: int) -> float:
    return clock_hz / (cd * (bdiv + 1))


def line_level(data: bytes, t: float) -> int:
    """The level of an 8N1 line, t sender bit times after the first start bit begins."""
    bit = int(t)
    frame, pos = divmod(bit, 10)
    if t < 0 or frame >= len(data):
        return 1
    return 0 if pos == 0 else 1 if pos == 9 else data[frame] >> (pos - 1) & 1


def receive(data: bytes, ratio: float) -> bytes:
    """What a terminal reads when the sender is `ratio` times as fast as the terminal expects."""
    out, t, end = bytearray(), 0.0, len(data) * 10 + 5
    step = ratio                               # one terminal bit time, in sender bit times
    while t < end:
        while t < end and line_level(data, t):   # wait for the line to fall
            t += 0.01
        if t >= end:
            break
        bits = [line_level(data, t + (i + 1.5) * step) for i in range(8)]
        out.append(sum(b << i for i, b in enumerate(bits)))
        t += 9.5 * step                          # the middle of the stop bit
        while t < end and not line_level(data, t):
            t += 0.01                            # a real receiver waits for the line to be idle again
    return bytes(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--told", type=float, default=100, help="MHz, the UART clock in xparameters.h")
    ap.add_argument("--real", type=float, default=100, help="MHz, the clock the chip really has")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--readable-at", type=float)
    ap.add_argument("--edge", action="store_true")
    a = ap.parse_args()
    if a.edge:
        for percent in (-6, -5, -2, 0, 2, 4, 4.5, 5.5):
            text = repr(receive(LINE, 1 + percent / 100))[2:-1]
            print(f"sender {percent:+4.1f} %   {text if len(text) < 48 else text[:48] + '...'}")
        return
    cd, bdiv = divisors(round(a.told * 1e6), a.baud)
    if a.readable_at:
        ratio = a.readable_at / a.baud
        print(f"ratio {ratio:.3f}: the UART clock is {a.told * ratio:.1f} MHz, not {a.told:g}")
        for why, r in COMMON.items():
            if abs(r / ratio - 1) < 0.03:
                print("  fits:", why)
        return
    wire = actual(a.real * 1e6, cd, bdiv)
    print(f"the driver writes CD = {cd}, BDIV = {bdiv}")
    print(f"on the wire: {wire:.0f} baud, {100 * (wire / a.baud - 1):+.2f} % from {a.baud}")
    print("the terminal shows", receive(b"Hello World\r\n", wire / a.baud))


if __name__ == "__main__":
    main()
