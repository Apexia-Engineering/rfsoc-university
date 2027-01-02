# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""How many DSP48E2 slices should a multiplier take, and how long can it accumulate?

    python3 dsp_count.py 16 16            one signed 16 x 16 multiplier
    python3 dsp_count.py 32 32            one that needs more than one slice
    python3 dsp_count.py 16 16 --terms 4096

A DSP48E2 multiplies 27 x 18 bits, both signed (UG579). A wider signed operand is split into a
signed top piece and unsigned lower pieces, and an unsigned piece has to give up one bit, because
the multiplier would read its top bit as a sign. So each extra piece adds 26 or 17 bits.
"""
from __future__ import annotations

import argparse
import math


def pieces(width: int, port: int) -> int:
    """Pieces of a signed operand on a port of `port` bits: the first gives port, the rest port - 1."""
    return 1 if width <= port else 1 + math.ceil((width - port) / (port - 1))


def dsps(a: int, b: int) -> int:
    """Slices for a signed a x b product: one per pair of pieces, with the better way round."""
    return min(pieces(a, 27) * pieces(b, 18), pieces(b, 27) * pieces(a, 18))


def guard_terms(a: int, b: int, acc: int = 48) -> int:
    """How many full-scale signed products the accumulator can add without wrapping."""
    # The largest product is (-2^(a-1)) * (-2^(b-1)) = 2^(a+b-2); the accumulator tops out at 2^(acc-1) - 1.
    return ((1 << (acc - 1)) - 1) // (1 << (a + b - 2))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("a", type=int)
    ap.add_argument("b", type=int)
    ap.add_argument("--terms", type=int, help="products in each sum")
    args = ap.parse_args()
    n = dsps(args.a, args.b)
    print(f"{args.a} x {args.b} signed: {n} DSP48E2, product {args.a + args.b} bits")
    if n == 1:
        g = guard_terms(args.a, args.b)
        print(f"  the 48-bit accumulator holds {g} worst-case products before it can wrap")
        if args.terms:
            print(f"  {args.terms} terms: {'safe' if args.terms <= g else 'can overflow'}")


if __name__ == "__main__":
    main()
