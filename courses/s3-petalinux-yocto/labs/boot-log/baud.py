#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Send text through a simulated serial line and read it at another speed.

    python3 baud.py

A UART sends each byte as a start bit (low), eight data bits with the lowest first, and a stop bit
(high). The receiver waits for a falling edge, then samples the middle of each bit by its own clock.
"""
from __future__ import annotations

TEXT = "U-Boot 2026.01\r\n"


def line_level(data: bytes, t: float) -> int:
    """The level of the line at time t, in transmitted bit times. Idle is high."""
    if t < 0 or t >= 10 * len(data):
        return 1
    byte, bit = divmod(int(t), 10)
    return 0 if bit == 0 else 1 if bit == 9 else (data[byte] >> (bit - 1)) & 1


def receive(data: bytes, tx_baud: float, rx_baud: float) -> tuple[bytes, int]:
    """What a receiver at rx_baud makes of it: the bytes, and how many had a low stop bit."""
    step = tx_baud / rx_baud            # one receiver bit, in transmitted bit times
    fine, t, out, framing = min(step, 1.0) / 16, -1.0, bytearray(), 0
    while t < 10 * len(data):
        if line_level(data, t) == 1 and line_level(data, t + fine) == 0:
            start = t + fine
            bits = [line_level(data, start + (i + 0.5) * step) for i in range(10)]
            if bits[0] == 0:            # still low in the middle: a real start bit
                out.append(sum(b << i for i, b in enumerate(bits[1:9])))
                framing += bits[9] == 0
                t = start + 9.5 * step
                continue
        t += fine
    return bytes(out), framing


def tolerance(data: bytes, step: float = 0.001) -> float:
    """The largest speed error, as a fraction, that still gives back every byte."""
    e = 0.0
    while all(receive(data, 1.0, 1.0 + s * (e + step))[0] == data for s in (1, -1)):
        e += step
    return e


if __name__ == "__main__":
    sent = TEXT.encode()
    print(f"sent at 115200: {TEXT.strip()!r}")
    for rx in (115200, 117000, 57600, 38400, 9600, 230400, 921600):
        got, framing = receive(sent, 115200, rx)
        print(f"read at {rx:>6}: {len(got):>3} bytes, {framing} framing errors  {got!r}")
    print(f"every byte survives a speed error up to about {tolerance(bytes(range(1, 255))):.1%}")
