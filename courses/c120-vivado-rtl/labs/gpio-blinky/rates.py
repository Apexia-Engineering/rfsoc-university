#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What an LED does when it shows one bit of a counter, and how bright a duty cycle looks.

    python3 rates.py                 a 100 MHz counter
    python3 rates.py --mhz 307.2     another clock
"""
import argparse


def bit_hz(mhz: float, bit: int) -> float:
    """Bit n of a counter goes through on and off once every 2^(n+1) clocks."""
    return mhz * 1e6 / 2 ** (bit + 1)


def lightness(duty: float) -> float:
    """CIE 1976 lightness, 0 to 100, of a light that is on for this fraction of the time."""
    return 116 * duty ** (1 / 3) - 16 if duty > (6 / 29) ** 3 else duty * (29 / 3) ** 3


def duty_for(light: float) -> float:
    """The duty cycle that looks `light` bright, 0 to 100."""
    return ((light + 16) / 116) ** 3 if light > 8 else light * (3 / 29) ** 3


def seen(hz: float) -> str:
    return "blinks" if hz < 15 else "flickers" if hz < 90 else "looks steadily half on"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mhz", type=float, default=100.0)
    mhz = ap.parse_args().mhz
    for n in (28, 27, 26, 25, 24, 22, 20, 19, 16, 10):
        print(f"bit {n:2}  {bit_hz(mhz, n):12.3f} Hz  {seen(bit_hz(mhz, n))}")
    print()
    for d in (0.01, 0.05, 0.184, 0.5, 0.75, 1.0):
        print(f"on {d:6.1%} of the time  looks {lightness(d):5.1f} of 100")
