#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Clocks and multipliers per stage: can this chain keep up, and what does it cost?

    python3 budget.py        the capstone DDC at a 307.2 MHz fabric clock
"""
from __future__ import annotations

from dataclasses import dataclass
from math import ceil


@dataclass(frozen=True)
class Stage:
    name: str
    rate_msps: float        # how often the stage must finish one result
    products: int           # multiplications per result, on one rail
    rails: int = 1          # 2 for I and Q


def clocks_per_result(stage: Stage, clock_mhz: float) -> float:
    return clock_mhz / stage.rate_msps


def multipliers(stage: Stage, clock_mhz: float) -> int:
    """The fewest multipliers that keep up. Work is counted per rail, because rails do not share here."""
    return stage.rails * ceil(stage.products * stage.rate_msps / clock_mhz - 1e-9)


DDC = [
    Stage("mixer", 307.2, 1, 2),
    Stage("CIC, decimate by 8", 38.4, 0, 2),
    Stage("FIR, 31 taps, decimate by 2", 19.2, 16, 2),
]


def main(clock_mhz: float = 307.2) -> None:
    print(f"{'stage':30s}{'results':>12s}{'clocks each':>13s}{'products':>10s}{'multipliers':>13s}{'busy':>7s}")
    total = 0
    for s in DDC:
        n = multipliers(s, clock_mhz)
        total += n
        busy = s.rails * s.products * s.rate_msps / clock_mhz / n if n else 0
        print(f"{s.name:30s}{s.rate_msps:7.1f} MSPS{clocks_per_result(s, clock_mhz):13.0f}{s.rails * s.products:10d}{n:13d}{busy:7.0%}")
    print(f"{'total':30s}{'':12s}{'':13s}{'':10s}{total:13d}")


if __name__ == "__main__":
    main()
