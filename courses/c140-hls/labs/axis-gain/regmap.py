#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The AXI4-Lite registers Vitis HLS makes, worked out from the rules in UG1399.

    python3 regmap.py g:16                         offsets for one 16-bit argument
    python3 regmap.py src:64 dst:64 count:32       two 64-bit pointers and a number
    python3 regmap.py --decode 0xE                 what a value read from offset 0 means

The rules: offsets start at 0x10. An argument takes as many 32-bit words as it needs, and
one more that is kept for its control bits, used or not. The tool may still choose other
offsets, so the file it writes, x<top>_hw.h, decides. Compare before you trust either.
"""
from __future__ import annotations

import argparse

CONTROL = {0: "ap_start", 1: "ap_done", 2: "ap_idle", 3: "ap_ready", 7: "auto_restart"}


def offsets(arguments: list[tuple[str, int]], first: int = 0x10) -> list[tuple[str, int, int]]:
    """(name, offset, bits) for each argument, in the order of the C++ function."""
    out, at = [], first
    for name, bits in arguments:
        out.append((name, at, bits))
        words = (bits + 31) // 32
        at += 4 * (words + 1)
    return out


def decode(value: int) -> list[str]:
    """The names of the control bits that are 1."""
    return [name for bit, name in CONTROL.items() if value >> bit & 1]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("arguments", nargs="*", help="name:bits, in the order of the function's arguments")
    ap.add_argument("--decode", type=lambda s: int(s, 0), help="a value read from offset 0x00")
    a = ap.parse_args()
    if a.decode is not None:
        print(f"{a.decode:#04x}: {', '.join(decode(a.decode)) or 'no bit is set'}")
        return
    print("0x00  control: " + ", ".join(f"bit {b} {n}" for b, n in CONTROL.items()))
    print("0x04  global interrupt enable\n0x08  interrupt enable\n0x0c  interrupt status")
    for name, at, bits in offsets([(n, int(b)) for n, b in (x.split(":") for x in a.arguments)]):
        for w in range((bits + 31) // 32):
            print(f"{at + 4 * w:#04x}  {name}[{min(bits, 32 * w + 32) - 1}:{32 * w}]")


if __name__ == "__main__":
    main()
