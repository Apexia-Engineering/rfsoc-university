#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Read an AXI address map, check it, and say who owns an address.

    python3 address_map.py maps/rfsoc4x2_base.csv                      print and check the map
    python3 address_map.py maps/rfsoc4x2_base.csv --decode 0xB0030034  who answers there?
    python3 address_map.py base.tcl                                    the map in a block design's Tcl

A map is a CSV of name, base, size, or a block-design Tcl file that Vivado wrote. In Tcl, only the
assign_bd_address lines of the processor's address space are read.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from dataclasses import dataclass
from pathlib import Path

# The windows in which the processors of a Zynq UltraScale+ send a transaction to the PL
# (AMD UG1085, top-level system address map). Anything outside them never reaches your logic.
WINDOWS = [
    ("M_AXI_HPM0_LPD", 0x0_8000_0000, 512 << 20),
    ("M_AXI_HPM0_FPD", 0x0_A000_0000, 256 << 20),
    ("M_AXI_HPM1_FPD", 0x0_B000_0000, 256 << 20),
    ("M_AXI_HPM0_FPD", 0x4_0000_0000, 4 << 30),
    ("M_AXI_HPM1_FPD", 0x5_0000_0000, 4 << 30),
    ("M_AXI_HPM0_FPD", 0x10_0000_0000, 224 << 30),
    ("M_AXI_HPM1_FPD", 0x48_0000_0000, 224 << 30),
]


@dataclass(frozen=True)
class Segment:
    name: str
    base: int
    size: int

    @property
    def last(self) -> int:
        return self.base + self.size - 1


def human(n: int) -> str:
    for unit, shift in (("GB", 30), ("MB", 20), ("KB", 10)):
        if n >= 1 << shift and n % (1 << shift) == 0:
            return f"{n >> shift} {unit}"
    return f"{n} B"


def window(addr: int) -> tuple[str, int, int] | None:
    """The PS port whose window holds this address."""
    return next((w for w in WINDOWS if w[1] <= addr < w[1] + w[2]), None)


def decode(segs: list[Segment], addr: int) -> Segment | None:
    """The segment an interconnect would route this address to, or None for a hole."""
    return next((s for s in segs if s.base <= addr <= s.last), None)


def check(segs: list[Segment]) -> list[str]:
    """Every rule an interconnect needs, one sentence per broken one."""
    bad = []
    for s in segs:
        if s.size & (s.size - 1) or s.size < 4096:
            bad.append(f"{s.name}: a size of {s.size} bytes is not a power of two of at least 4 KB")
        elif s.base % s.size:
            bad.append(f"{s.name}: base 0x{s.base:X} is not a multiple of its size, {human(s.size)}")
        w = window(s.base)
        if w is None or s.last >= w[1] + w[2]:
            bad.append(f"{s.name}: 0x{s.base:X} to 0x{s.last:X} is not inside one PS-to-PL window")
    for a, b in zip(ordered := sorted(segs, key=lambda s: s.base), ordered[1:]):
        if b.base <= a.last:
            bad.append(f"{a.name} and {b.name} overlap from 0x{b.base:X} to 0x{min(a.last, b.last):X}")
    return bad


def load(path: Path) -> list[Segment]:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".tcl":
        # Vivado writes one line per segment. The processor's address space ends in /Data and has
        # no other slash; DMA engines and MicroBlazes have address spaces of their own.
        rule = re.compile(
            r"assign_bd_address -offset (0x[0-9A-Fa-f]+) -range (0x[0-9A-Fa-f]+) .*?"
            r"get_bd_addr_spaces zynq[^/\]]*/Data\] \[get_bd_addr_segs ([^\]]+)\]"
        )
        return [Segment("/".join(m[3].split("/")[:-2]), int(m[1], 16), int(m[2], 16)) for m in rule.finditer(text)]
    rows = csv.DictReader(line for line in text.splitlines() if line and not line.startswith("#"))
    return [Segment(r["name"], int(r["base"], 16), int(r["size"], 0)) for r in rows]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("map", type=Path)
    ap.add_argument("--decode", type=lambda s: int(s, 0), metavar="ADDR")
    args = ap.parse_args()
    segs = sorted(load(args.map), key=lambda s: s.base)
    if not segs:
        print(f"{args.map}: no segments of the processor's address space in here")
        return 1

    if args.decode is not None:
        s, w = decode(segs, args.decode), window(args.decode)
        if s:
            print(f"0x{args.decode:X} is {s.name}, offset 0x{args.decode - s.base:X}, through {w[0] if w else 'no PS port'}")
        elif w:
            print(f"0x{args.decode:X} is a hole: it goes out through {w[0]} and no slave owns it, so the answer is DECERR")
        else:
            print(f"0x{args.decode:X} never leaves the PS: no PS-to-PL window holds it")
        return 0

    for s in segs:
        w = window(s.base)
        print(f"0x{s.base:010X} to 0x{s.last:010X}  {human(s.size):>6}  {(w[0] if w else '?'):<14}  {s.name}")
    problems = check(segs)
    print(f"{len(segs)} segments, " + (f"{len(problems)} problem(s)" if problems else "no overlaps, all aligned"))
    for p in problems:
        print("  " + p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
