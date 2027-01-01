# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Does this filter need an FPGA? Count the multiplies before you choose the chip.

    python3 budget.py --rate 1e6 --taps 64 --cpu 168e6
    python3 budget.py --rate 245.76e6 --taps 64 --cpu 1.3e9 --complex

The processor line is a ceiling: `--macs` multiply-accumulates finished every
clock, with nothing lost to loads, loops, interrupts or cache misses. Real code
gets less. If the ceiling is already below what you need, no amount of tuning
will close the gap.
"""
from __future__ import annotations

import argparse
from math import ceil


def budget(rate: float, taps: int, cpu: float, macs: float = 1.0, fabric: float = 300e6, is_complex: bool = False) -> dict:
    """`is_complex`: complex samples through real taps, so two multiplies per tap."""
    per_sample = taps * (2 if is_complex else 1)
    need = rate * per_sample
    lanes = max(1, ceil(rate / fabric))          # samples that must arrive in each clock
    clocks_free = max(1, int(fabric // rate))    # clocks between samples, if the rate is slow
    return {
        "need": need,
        "cpu_clocks_per_sample": cpu / rate,
        "cpu_ceiling": cpu * macs,
        "cpu_load": need / (cpu * macs),
        "samples_per_clock": lanes,
        "multipliers": ceil(per_sample * lanes / clocks_free) if lanes == 1 else per_sample * lanes,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rate", type=float, default=1e6, help="sample rate in Hz")
    ap.add_argument("--taps", type=int, default=64)
    ap.add_argument("--cpu", type=float, default=168e6, help="processor clock in Hz")
    ap.add_argument("--macs", type=float, default=1.0, help="multiply-accumulates per processor clock, best case")
    ap.add_argument("--fabric", type=float, default=300e6, help="FPGA clock in Hz")
    ap.add_argument("--complex", action="store_true", help="complex samples, real taps")
    a = ap.parse_args()
    b = budget(a.rate, a.taps, a.cpu, a.macs, a.fabric, a.complex)
    print(f"needed     {b['need'] / 1e6:10.1f} million multiplies per second")
    print(f"processor  {b['cpu_ceiling'] / 1e6:10.1f} million at best, so {100 * b['cpu_load']:.0f} % of it; {b['cpu_clocks_per_sample']:.1f} clocks per sample")
    print(f"FPGA       {b['multipliers']:10d} multipliers at {a.fabric / 1e6:g} MHz, {b['samples_per_clock']} sample(s) per clock")


if __name__ == "__main__":
    main()
