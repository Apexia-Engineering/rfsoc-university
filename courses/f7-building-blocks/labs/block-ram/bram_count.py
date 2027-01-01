# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""How many block RAMs or UltraRAMs should a memory take? Work it out before synthesis tells you.

    python3 bram_count.py 1024 32            one write port, one read port (simple dual port)
    python3 bram_count.py 1024 32 --true     two ports that can each read or write
    python3 bram_count.py 65536 72           deep enough that UltraRAM is worth a look

The shapes are those of the UltraScale+ 36 Kb block RAM (UG573): each half is an 18 Kb block. The
count tiles one shape over the whole memory, which is what a synthesizer does unless it mixes
shapes, so a good tool may do slightly better on odd sizes and should never do much worse.
"""
from __future__ import annotations

import argparse

# (depth, width) of each shape
RAMB18_TDP = [(16384, 1), (8192, 2), (4096, 4), (2048, 9), (1024, 18)]
RAMB18_SDP = RAMB18_TDP + [(512, 36)]
RAMB36_TDP = [(32768, 1), (16384, 2), (8192, 4), (4096, 9), (2048, 18), (1024, 36)]
RAMB36_SDP = RAMB36_TDP + [(512, 72)]
URAM = (4096, 72)
KB = 1024


def up(a: int, b: int) -> int:
    return -(-a // b)


def bram(depth: int, width: int, true_dual: bool = False) -> tuple[float, str]:
    """(36 Kb blocks, the shape used). An 18 Kb block counts as 0.5, as in Vivado's report."""
    best = None
    for cost, shapes, name in ((0.5, RAMB18_TDP if true_dual else RAMB18_SDP, "RAMB18"),
                               (1.0, RAMB36_TDP if true_dual else RAMB36_SDP, "RAMB36")):
        for d, w in shapes:
            n = up(depth, d) * up(width, w)
            total = n * cost
            if best is None or total < best[0] or (total == best[0] and n < best[1]):
                best = (total, n, f"{n} x {name} as {d} x {w}")
    return best[0], best[2]


def uram(depth: int, width: int) -> int:
    return up(depth, URAM[0]) * up(width, URAM[1])


def fill(depth: int, width: int, blocks: float, kbits: int) -> float:
    """How much of the blocks' capacity the memory uses."""
    return depth * width / (blocks * kbits * KB)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("depth", type=int)
    ap.add_argument("width", type=int)
    ap.add_argument("--true", action="store_true", help="true dual port: both ports read and write")
    args = ap.parse_args()
    b, shape = bram(args.depth, args.width, args.true)
    u = uram(args.depth, args.width)
    print(f"{args.depth} x {args.width} = {args.depth * args.width / KB:.1f} Kb, "
          f"{'true' if args.true else 'simple'} dual port")
    print(f"  block RAM  {b:6.1f} of 1080  {shape}, {fill(args.depth, args.width, b, 36):.0%} full")
    print(f"  UltraRAM   {u:6d} of 80    {u} x URAM288 as 4096 x 72, {fill(args.depth, args.width, u, 288):.0%} full")


if __name__ == "__main__":
    main()
