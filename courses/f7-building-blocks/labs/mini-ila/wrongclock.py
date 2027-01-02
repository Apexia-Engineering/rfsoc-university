#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""One design, two captures: the ILA on the design's own clock, and the ILA on a slower one.

    make wrongclock

The design runs at 300 MHz. `valid` is high for one clock in every four, and `count` goes up by one
after each. The second ILA is clocked at 100 MHz, so it sees every third clock of the design.
"""
from __future__ import annotations


def design(clocks: int) -> tuple[list[int], list[int]]:
    """valid and count, one entry per 300 MHz clock."""
    valid = [int(n % 4 == 0) for n in range(clocks)]
    count, total = [], 0
    for v in valid:
        count.append(total)
        total += v
    return valid, count


def show(title: str, valid: list[int], count: list[int], n: int = 20) -> None:
    print(title)
    print("  sample " + " ".join(f"{i:2}" for i in range(n)))
    print("  valid  " + " ".join(f"{v:2}" for v in valid[:n]))
    print("  count  " + " ".join(f"{c:2}" for c in count[:n]))
    pulses = sum(valid[:n])
    print(f"  {pulses} valid pulses, count went up by {count[n - 1] - count[0]}\n")


def main() -> None:
    valid, count = design(300)
    show("ILA clocked at 300 MHz, the design's clock", valid, count)
    show("ILA clocked at 100 MHz", valid[::3], count[::3])


if __name__ == "__main__":
    main()
