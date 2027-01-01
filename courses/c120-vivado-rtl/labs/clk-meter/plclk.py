#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Which clocks can the processor give the logic?

    python3 plclk.py                     the frequencies an RFSoC design tends to want
    python3 plclk.py 307.2 250           your own list, in MHz
    python3 plclk.py --decode 0x01010F00 what a PL0_REF_CTRL register value means

A pl_clk is one PLL output divided by two 6-bit numbers. In Real Digital's settings for the RFSoC
4x2 the I/O PLL runs at 33.33333 MHz x 90 / 2 = 1,500 MHz.
"""
from __future__ import annotations

import argparse

REF_MHZ, FBDIV, DIV2 = 33.33333, 90, 2
IOPLL = REF_MHZ * FBDIV / DIV2
PRODUCTS = sorted({a * b for a in range(1, 64) for b in range(1, 64)})
WANTED = (100, 122.88, 150, 200, 245.76, 250, 300, 307.2, 333.333, 491.52)


def nearest(mhz: float, pll: float = IOPLL) -> tuple[float, int]:
    """The closest frequency there is, and the divider that makes it."""
    d = min(PRODUCTS, key=lambda p: abs(pll / p - mhz))
    return pll / d, d


def decode(reg: int, pll: float = IOPLL) -> str:
    """PL0_REF_CTRL: bits 2 to 0 source, 13 to 8 divisor 0, 21 to 16 divisor 1, 24 clock on."""
    source = {0: "IOPLL", 2: "RPLL", 3: "DPLL"}.get(reg & 7, "reserved source")
    d0, d1, on = reg >> 8 & 63, reg >> 16 & 63, reg >> 24 & 1
    state = "on" if on else "OFF"
    rate = f", {pll / (d0 * d1):.6f} MHz if {source} runs at {pll:.0f} MHz" if d0 and d1 else ", divide by zero"
    return f"{source} / {d0} / {d1}{rate}, clock {state}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mhz", nargs="*", type=float)
    ap.add_argument("--decode", type=lambda s: int(s, 0))
    a = ap.parse_args()
    if a.decode is not None:
        print(decode(a.decode))
        return
    print(f"I/O PLL at {IOPLL:.6f} MHz\n requested      actual  divider    error")
    for f in a.mhz or WANTED:
        got, d = nearest(f)
        print(f"{f:10.3f}  {got:10.6f}  {d:7}  {100 * (got / f - 1):+6.2f} %")


if __name__ == "__main__":
    main()
