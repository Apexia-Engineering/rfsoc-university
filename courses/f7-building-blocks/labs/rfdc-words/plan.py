#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Words per clock and fabric clock for one RF-ADC stream, from the equations in AMD PG269.

    python3 plan.py 4915.2 2          every option for 4915.2 MSPS, decimated by 2
    python3 plan.py 2457.6 8 --quad   a quad tile, where one stream carries I and Q

    data rate = sample rate x (2 if the stream interleaves I and Q) / decimation
    clock     = data rate / words per clock

A dual ADC tile, such as those of the XCZU48DR, puts I and Q on two streams. A quad tile, such as
those of the XCZU49DR, puts both on one. Limits for Gen 3 parts: 12 words of 16 bits a clock
(PG269) and 614 MHz at the converter interface (DS926).
"""
from __future__ import annotations

import argparse

MAX_WORDS = 12
MAX_MHZ = 614.0


def data_rate(msps: float, decimation: int, interleaved: bool = False) -> float:
    """Million 16-bit words a second on one stream."""
    return msps * (2 if interleaved else 1) / decimation


def options(msps: float, decimation: int, interleaved: bool = False) -> list[tuple[int, float, int]]:
    """(words per clock, clock in MHz, stream width in bits) for every choice the limits allow."""
    rate = data_rate(msps, decimation, interleaved)
    return [(w, rate / w, 16 * w) for w in range(1, MAX_WORDS + 1) if rate / w <= MAX_MHZ]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("msps", type=float)
    ap.add_argument("decimation", type=int)
    ap.add_argument("--quad", action="store_true", help="I and Q share one stream")
    args = ap.parse_args()
    rate = data_rate(args.msps, args.decimation, args.quad)
    print(f"{rate:g} million words a second, {rate * 2:g} MB/s on each stream")
    for words, mhz, width in options(args.msps, args.decimation, args.quad):
        print(f"{words:3} words  {width:4} bits  {mhz:8.3f} MHz")


if __name__ == "__main__":
    main()
