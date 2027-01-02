# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What a delay or a small memory costs in LUTs, flip-flops or block RAM, by hand.

    python3 lut_cost.py --delay 200 --width 32
    python3 lut_cost.py --depth 64 --width 36

The rules are those of the UltraScale+ SLICEM (UG574): a LUT holds 32 places of a shift register,
64 bits of RAM, or 32 bits of each of two RAMs; eight of them make one CLB.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "block-ram"))
import bram_count  # noqa: E402


def up(a: int, b: int) -> int:
    return -(-a // b)


def srl_luts(width: int, delay: int, out_reg: bool = True) -> int:
    """LUTs for a fixed delay. With out_reg, the last place is a flip-flop, which is faster."""
    return width * up(max(delay - int(out_reg), 1), 32)


def lutram_luts(width: int, depth: int) -> int:
    """LUTs for a simple dual-port RAM: one write address, one separate read address.

    In each group of four or eight LUTs, one is spent on bringing in the write address. So eight
    LUTs hold 32 x 14 or 64 x 7, and four hold 32 x 6 or 64 x 3. Deeper than 64 needs more groups,
    plus a few LUTs per bit to choose between them, which are not counted here.
    """
    eight, four, rows = (14, 6, 1) if depth <= 32 else (7, 3, up(depth, 64))
    groups, rest = divmod(width, eight)
    return rows * (8 * groups + (0 if rest == 0 else 4 if rest <= four else 8))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--width", type=int, default=32)
    ap.add_argument("--delay", type=int, help="a fixed delay of this many clocks")
    ap.add_argument("--depth", type=int, help="a simple dual-port RAM of this many words")
    args = ap.parse_args()
    if args.delay:
        b, shape = bram_count.bram(args.delay, args.width)
        print(f"{args.width} bits delayed by {args.delay} clocks")
        print(f"  flip-flops  {args.width * args.delay:6d} FF, if every place is reset or read")
        print(f"  SRL         {srl_luts(args.width, args.delay):6d} LUT and {args.width} FF on the output")
        print(f"  block RAM   {b:6.1f} BRAM36 and a counter of {max(args.delay - 1, 1).bit_length()} bits  ({shape})")
    if args.depth:
        b, shape = bram_count.bram(args.depth, args.width)
        n = lutram_luts(args.width, args.depth)
        print(f"{args.depth} x {args.width} simple dual-port RAM")
        print(f"  flip-flops  {args.width * args.depth:6d} FF, plus the read multiplexer")
        print(f"  LUTRAM      {n:6d} LUT, read in the same clock")
        print(f"  block RAM   {b:6.1f} BRAM36, read one clock later  ({shape})")


if __name__ == "__main__":
    main()
