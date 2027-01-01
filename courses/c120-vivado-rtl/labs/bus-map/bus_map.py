#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Check the address map of every master in a block design, not only the processor's.

    python3 bus_map.py design.tcl                          all maps in a Tcl file Vivado wrote
    python3 bus_map.py maps/base_overlay.csv               the RFSoC 4x2 base overlay's
    python3 bus_map.py maps/base_overlay.csv --find 0xB00C0008
    python3 bus_map.py maps/base_overlay.csv --buffer 0x870000000 131072
    python3 bus_map.py --place 64K 4K 256K 64K --from 0xA0000000

In a block design every master has an address space of its own. The processor's is the one people
look at. A DMA engine has one too, and if the memory is missing from it, the DMA cannot reach it.

Rules: a range is a power of two and starts at a multiple of its own size, and no two ranges of one
master overlap (AMD PG247). It is at least 4 KB, because an AXI burst may not cross a 4 KB line.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from dataclasses import dataclass
from pathlib import Path

KB, MB, GB = 1 << 10, 1 << 20, 1 << 30
# Where the PS memory controller puts DDR for a master in the PL (AMD UG1085): the first 2 GB at
# zero, everything above that from 0x8_0000_0000.
DDR_LOW = (0x0, 2 * GB)
DDR_HIGH = (0x8_0000_0000, 32 * GB)


@dataclass(frozen=True)
class Segment:
    space: str          # the master whose map this is
    name: str           # the slave
    base: int
    size: int

    @property
    def last(self) -> int:
        return self.base + self.size - 1

    def holds(self, addr: int) -> bool:
        return self.base <= addr <= self.last


def size_text(n: int) -> str:
    for unit, name in ((GB, "GB"), (MB, "MB"), (KB, "KB")):
        if n >= unit and n % unit == 0:
            return f"{n // unit} {name}"
    return f"{n} B"


def size_value(text: str) -> int:
    m = re.fullmatch(r"(\d+)\s*([KMG]?)B?", text.strip(), re.I)
    if not m:
        raise argparse.ArgumentTypeError(f"not a size: {text}")
    return int(m[1]) * {"": 1, "K": KB, "M": MB, "G": GB}[m[2].upper()]


LINE = re.compile(r"assign_bd_address\s+-offset\s+(\w+)\s+-range\s+(\w+)\s.*?"
                  r"-target_address_space\s+\[get_bd_addr_spaces\s+([^\]]+)\]\s+\[get_bd_addr_segs\s+([^\]]+)\]")


def read_tcl(text: str) -> list[Segment]:
    return [Segment(m[3].strip(), m[4].strip(), int(m[1], 16), int(m[2], 16)) for m in LINE.finditer(text)]


def read_csv(text: str) -> list[Segment]:
    rows = csv.DictReader(line for line in text.splitlines() if line and not line.startswith("#"))
    return [Segment(r["space"], r["slave"], int(r["base"], 16), int(r["size"], 16)) for r in rows]


def load(path: Path) -> list[Segment]:
    text = path.read_text(encoding="utf-8")
    return read_tcl(text) if path.suffix == ".tcl" else read_csv(text)


def spaces(segs: list[Segment]) -> dict[str, list[Segment]]:
    out: dict[str, list[Segment]] = {}
    for s in segs:
        out.setdefault(s.space, []).append(s)
    return {k: sorted(v, key=lambda s: s.base) for k, v in out.items()}


def problems(segs: list[Segment]) -> list[str]:
    """What the tools would refuse."""
    out = []
    for space, ours in spaces(segs).items():
        for s in ours:
            if s.size < 4 * KB or s.size & (s.size - 1):
                out.append(f"{space}: {s.name} has a range of {s.size} bytes, not a power of two of 4 KB or more")
            elif s.base % s.size:
                out.append(f"{space}: {s.name} at 0x{s.base:X} is not a multiple of its range, {size_text(s.size)}")
        for a, b in zip(ours, ours[1:]):
            if b.base <= a.last:
                out.append(f"{space}: {a.name} (0x{a.base:X} to 0x{a.last:X}) overlaps {b.name} at 0x{b.base:X}")
    return out


def warnings(segs: list[Segment]) -> list[str]:
    """What the tools allow and you may still not want: a DMA that sees only part of the PS memory."""
    out = []
    for space, ours in spaces(segs).items():
        low = any(s.holds(DDR_LOW[0]) and "DDR" in s.name for s in ours)
        high = any(s.holds(DDR_HIGH[0]) and "DDR" in s.name for s in ours)
        if low != high:
            out.append(f"{space}: reaches only the {'first 2 GB' if low else 'upper part'} of the PS memory")
    return out


def find(segs: list[Segment], addr: int) -> list[Segment]:
    return [s for s in segs if s.holds(addr)]


def buffer_ok(segs: list[Segment], space: str, base: int, size: int) -> bool:
    """Can this master reach every byte of the buffer?"""
    at, end = base, base + size
    while at < end:
        seg = next((s for s in segs if s.space == space and s.holds(at)), None)
        if seg is None:
            return False
        at = seg.last + 1
    return True


def place(sizes: list[int], start: int) -> list[int]:
    """Give each range, in order, the lowest free address that is a multiple of its size."""
    out, at = [], start
    for n in sizes:
        at = (at + n - 1) // n * n
        out.append(at)
        at += n
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?", type=Path)
    ap.add_argument("--find", type=lambda s: int(s, 0), help="who answers at this address, for each master")
    ap.add_argument("--buffer", nargs=2, type=lambda s: int(s, 0), metavar=("BASE", "BYTES"),
                    help="which DMA engines can reach this buffer")
    ap.add_argument("--place", nargs="+", type=size_value, help="ranges to place, in order, such as 64K 4K")
    ap.add_argument("--from", dest="start", type=lambda s: int(s, 0), default=0xA0000000)
    args = ap.parse_args(argv)

    if args.place:
        for n, base in zip(args.place, place(args.place, args.start)):
            print(f"{size_text(n):>7}  0x{base:09X} to 0x{base + n - 1:09X}")
        return 0
    if not args.file:
        ap.error("give a map, or --place")
    segs = load(args.file)
    if args.find is not None:
        hits = find(segs, args.find)
        for s in hits:
            print(f"{s.space}: {s.name}, offset 0x{args.find - s.base:X} of {size_text(s.size)}")
        if not hits:
            print(f"0x{args.find:X}: a hole in every map. The interconnect answers DECERR.")
        return 0
    if args.buffer:
        for space in spaces(segs):
            if "dma" in space.lower():
                ok = buffer_ok(segs, space, *args.buffer)
                print(f"{'reaches it' if ok else 'DECERR    '}  {space}")
        return 0
    for space, ours in spaces(segs).items():
        print(f"{space}: {len(ours)} range{'s' if len(ours) > 1 else ''}, 0x{ours[0].base:X} to 0x{ours[-1].last:X}")
    bad, odd = problems(segs), warnings(segs)
    for p in bad:
        print("problem:", p)
    for w in odd:
        print("check:", w)
    print("no overlap, every range aligned" if not bad else f"{len(bad)} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
