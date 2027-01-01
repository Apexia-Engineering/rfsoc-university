#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""How many interrupts a processor can take, and how long a device may have to wait for it.

    python3 irq_model.py                            the two tables of module 5
    python3 irq_model.py --cost-us 1.3              with the cost that you measured on your board
    python3 irq_model.py --rate-mbs 3932.16 --fifo-kb 64

The cost of 2 us per interrupt is an assumption, until you have run the lab's program on a board.
"""
from __future__ import annotations

import argparse


def simulate(rate_hz: float, cost_s: float, seconds: float = 0.1) -> tuple[float, float]:
    """A periodic event whose line sets one pending bit. Returns (handled per second, share left to main)."""
    now = busy = 0.0
    handled = k = 0
    while True:
        event = k / rate_hz
        if event >= seconds:
            break
        now = max(now, event)          # the processor is free: wait for the event
        k = max(k, int(now * rate_hz + 1e-6)) + 1   # all events up to now have set the same bit: they count once
        now += cost_s
        busy += cost_s
        handled += 1
    return handled / seconds, max(0.0, 1 - busy / seconds)


def block_rate(bytes_per_second: float, block_bytes: float) -> float:
    return bytes_per_second / block_bytes


def fifo_time(bytes_per_second: float, fifo_bytes: float) -> float:
    """How long the device can go on filling its FIFO while nobody answers."""
    return fifo_bytes / bytes_per_second


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cost-us", type=float, default=2.0)
    ap.add_argument("--rate-mbs", type=float, default=1228.8, help="data rate in MB/s (one MB is 1e6 bytes)")
    ap.add_argument("--fifo-kb", type=float, default=16.0, help="FIFO in front of the DMA, in KiB")
    a = ap.parse_args(argv)
    cost, rate = a.cost_us * 1e-6, a.rate_mbs * 1e6
    print(f"{a.cost_us:g} us per interrupt")
    print("    asked    handled   left for the main program")
    for hz in (1e3, 1e4, 1e5, 4e5, 5e5, 1e6):
        handled, left = simulate(hz, cost)
        print(f"{hz:9.0f}  {handled:9.0f}   {100 * left:5.1f} %")
    print(f"\n{a.rate_mbs:g} MB/s, one interrupt per block")
    print("    block   interrupts/s   processor")
    for kib in (1, 4, 16, 64, 1024):
        f = block_rate(rate, kib * 1024)
        print(f"{kib:5d} KiB   {f:10.0f}   {100 * min(1, f * cost):5.1f} %")
    print(f"\na FIFO of {a.fifo_kb:g} KiB is full after {1e6 * fifo_time(rate, a.fifo_kb * 1024):.1f} us")


if __name__ == "__main__":
    main()
