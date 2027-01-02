#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The sums to do before you build a capture path. 120 module 11.

    python3 fifo_size.py rates                     what each ADC setting asks of a memory port
    python3 fifo_size.py stall --mbps 1228.8 --stall-us 5      FIFO depth to ride out a pause
    python3 fifo_size.py burst --mbps 9830.4 --out 4800 --samples 32768     a port that is too slow
    python3 fifo_size.py clocks --in 307.2 --out 300 --depth 1024     same width, slower reader

Rates in MB/s, where M is 10^6. A "beat" is one word of the stream, 16 bytes unless --beat says.
"""
from __future__ import annotations

import argparse
import math

HP_PORT = 16 * 300.0          # one PS memory port: 128 bits at 300 MHz, MB/s
DDR_PEAK = 8 * 2400.0         # 64-bit DDR4 at 2400 MT/s, MB/s: nothing gets all of it
S2MM_SHARE = 0.7464           # what PG021 measured of the theory for the AXI DMA's write side

SETTINGS = [                  # name, complex or real samples per microsecond, bytes each, ADCs
    ("one ADC, I/Q, decimate by 16", 307.2, 4, 1),
    ("one ADC, I/Q, decimate by 8", 614.4, 4, 1),
    ("one ADC, I/Q, decimate by 4", 1228.8, 4, 1),
    ("one ADC, I/Q, decimate by 2", 2457.6, 4, 1),
    ("one ADC, real, no decimation", 4915.2, 2, 1),
    ("four ADCs, I/Q, decimate by 2", 2457.6, 4, 4),
]


def rate(msps: float, sample_bytes: int, adcs: int = 1) -> float:
    return msps * sample_bytes * adcs


def stall_beats(mbps: float, stall_us: float, beat: int = 16) -> int:
    """Beats that arrive while the reader is away."""
    return math.ceil(mbps * stall_us / beat - 1e-9)


def catch_up_us(mbps_in: float, mbps_out: float, stall_us: float) -> float:
    """Time to empty the FIFO again after a stall. Infinite if the reader is not faster."""
    spare = mbps_out - mbps_in
    return math.inf if spare <= 0 else mbps_in * stall_us / spare


def burst_bytes(mbps_in: float, mbps_out: float, total: float) -> float:
    """Most bytes waiting when `total` bytes arrive faster than they can leave."""
    return total * max(0.0, 1 - mbps_out / mbps_in)


def clock_mismatch(f_in: float, f_out: float, depth: int) -> tuple[float, float]:
    """Same width, reader slower. (beats before the first loss, then one lost in every ...)."""
    if f_out >= f_in:
        return math.inf, math.inf
    return depth / (1 - f_out / f_in), f_in / (f_in - f_out)


def power_of_two(beats: float) -> int:
    return 1 << max(4, math.ceil(math.log2(max(beats, 1))))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("rates")
    p = sub.add_parser("stall")
    p.add_argument("--mbps", type=float, required=True)
    p.add_argument("--out", type=float, default=HP_PORT * S2MM_SHARE)
    p.add_argument("--stall-us", type=float, required=True)
    p.add_argument("--beat", type=int, default=16)
    p = sub.add_parser("burst")
    p.add_argument("--mbps", type=float, required=True)
    p.add_argument("--out", type=float, required=True)
    p.add_argument("--samples", type=int, required=True)
    p.add_argument("--sample-bytes", type=int, default=4)
    p = sub.add_parser("clocks")
    p.add_argument("--in", dest="f_in", type=float, required=True)
    p.add_argument("--out", type=float, required=True)
    p.add_argument("--depth", type=int, required=True)
    a = ap.parse_args(argv)

    if a.cmd == "rates":
        print(f"{'setting':32}{'MB/s':>9}{'of one port':>13}{'of DDR4 peak':>14}")
        for name, msps, size, adcs in SETTINGS:
            r = rate(msps, size, adcs)
            print(f"{name:32}{r:9.1f}{100 * r / HP_PORT:12.0f}%{100 * r / DDR_PEAK:13.0f}%")
        print(f"one port: 128 bits at 300 MHz = {HP_PORT:.0f} MB/s. DDR4: 64 bits at 2400 MT/s = {DDR_PEAK:.0f} MB/s")
    elif a.cmd == "stall":
        need = stall_beats(a.mbps, a.stall_us, a.beat)
        print(f"{need} beats of {a.beat} bytes arrive in {a.stall_us:g} us. "
              f"Depth {power_of_two(2 * need)} leaves a factor of two or more.")
        t = catch_up_us(a.mbps, a.out, a.stall_us)
        print("the reader is not faster than the writer: no depth is enough" if math.isinf(t) else
              f"reading at {a.out:.0f} MB/s, the FIFO is empty again {t:.2f} us later")
    elif a.cmd == "burst":
        total = a.samples * a.sample_bytes
        held = burst_bytes(a.mbps, a.out, total)
        print(f"{total} bytes arrive in {total / a.mbps:.2f} us and {min(total, total * a.out / a.mbps):.0f} can leave. "
              f"{held:.0f} bytes ({100 * held / total:.0f} %) have to wait in a FIFO.")
    else:
        first, every = clock_mismatch(a.f_in, a.out, a.depth)
        print("the reader keeps up: nothing is lost" if math.isinf(first) else
              f"{first:.0f} beats go through, then one in every {every:.2f} is lost: {a.f_in - a.out:.1f} million a second")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
