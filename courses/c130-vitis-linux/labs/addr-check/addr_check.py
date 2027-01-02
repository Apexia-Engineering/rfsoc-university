#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Whose address is this, why did it abort, and do two programs sit on each other? 130 module 4.

    python3 addr_check.py where 0xA0040034 [--xsa design.xsa]
    python3 addr_check.py fault 0x96000010 0xA0050000 [--xsa design.xsa]
    python3 addr_check.py elf app.elf [r5.elf] [--buffers out,in]

The regions and how a bare-metal A53 program sees them come from AMD's own translation table in the
standalone BSP, and the ESR codes from ARM's Cortex-A53 manual.
"""
from __future__ import annotations

import argparse
import struct
import sys
from dataclasses import dataclass
from pathlib import Path

CACHED, DEVICE, FAULT = "memory, cached", "device, not cached", "nothing: the access faults"
REGIONS = [   # first, last, what it is, how the A53's table maps it
    (0x0, 0x7FFFFFFF, "DDR, low 2 GB", CACHED),
    (0x80000000, 0x9FFFFFFF, "PL through M_AXI_HPM0_LPD", DEVICE),
    (0xA0000000, 0xAFFFFFFF, "PL through M_AXI_HPM0_FPD", DEVICE),
    (0xB0000000, 0xBFFFFFFF, "PL through M_AXI_HPM1_FPD", DEVICE),
    (0xC0000000, 0xDFFFFFFF, "QSPI flash, read as memory", DEVICE),
    (0xE0000000, 0xEFFFFFFF, "PCIe, low window", DEVICE),
    (0xF0000000, 0xF7FFFFFF, "reserved", FAULT),
    (0xF8000000, 0xF8FFFFFF, "CoreSight trace", DEVICE),
    (0xF9000000, 0xF91FFFFF, "the A53's interrupt controller", DEVICE),
    (0xF9200000, 0xFCFFFFFF, "reserved", FAULT),
    (0xFD000000, 0xFDFFFFFF, "registers of the full-power domain", DEVICE),
    (0xFE000000, 0xFEFFFFFF, "registers of the low-power domain, upper part", DEVICE),
    (0xFF000000, 0xFFBFFFFF, "registers of the low-power domain: UART, timers, GPIO", DEVICE),
    (0xFFC00000, 0xFFDFFFFF, "configuration and power management units", DEVICE),
    (0xFFE00000, 0xFFEFFFFF, "the R5's tightly coupled memory and caches, global addresses", CACHED),
    (0xFFF00000, 0xFFFBFFFF, "reserved, although the table maps it", CACHED),
    (0xFFFC0000, 0xFFFFFFFF, "on-chip memory, 256 KB", CACHED),
    (0x100000000, 0x3FFFFFFFF, "reserved", FAULT),
    (0x400000000, 0x4FFFFFFFF, "PL through M_AXI_HPM0_FPD", DEVICE),
    (0x500000000, 0x5FFFFFFFF, "PL through M_AXI_HPM1_FPD", DEVICE),
    (0x600000000, 0x7FFFFFFFF, "PCIe", DEVICE),
    (0x800000000, 0xFFFFFFFFF, "DDR, high part, as much as the board has", CACHED),
    (0x1000000000, 0xBFFFFFFFFF, "PL and PCIe, high windows", DEVICE),
]


@dataclass
class Where:
    region: str
    mapping: str
    block: str | None = None     # the PL block that answers, when a design is given
    in_pl: bool = False

    def __str__(self) -> str:
        text = f"{self.region}. A53 program: {self.mapping}"
        if self.in_pl:
            text += f". In this design: {self.block or 'no block at this address'}"
        return text


def where(addr: int, blocks: list[tuple[int, int, str]] | None = None) -> Where:
    for first, last, name, mapping in REGIONS:
        if first <= addr <= last:
            w = Where(name, mapping)
            if blocks is not None and name.startswith("PL"):
                w.in_pl = True
                w.block = next((n for a, b, n in blocks if a <= addr <= b), None)
            return w
    return Where("beyond the map", FAULT)


CLASSES = {0x00: "an instruction that does not exist", 0x07: "floating point while it is switched off",
           0x15: "a system call", 0x20: "instruction abort, from a lower level", 0x21: "instruction abort",
           0x22: "program counter not a multiple of 4", 0x24: "data abort, from a lower level", 0x25: "data abort",
           0x26: "stack pointer not a multiple of 16", 0x2F: "SError: an access failed some time ago"}


def fault(esr: int, far: int, blocks=None) -> list[str]:
    """What an ESR value says, and the first thing to look at."""
    kind, code = esr >> 26 & 0x3F, esr & 0x3F
    out = [f"EC 0x{kind:02X}: {CLASSES.get(kind, 'see the ESR chapter of the ARM manual')}"]
    if kind == 0x2F:
        return out + ["no address is recorded. Suspect the last writes to the PL or to a device, not this line of code"]
    if kind not in (0x20, 0x21, 0x24, 0x25):
        return out
    data = kind in (0x24, 0x25)
    verb = ("write to" if esr & 0x40 else "read from") if data else "jump to"
    out.append(f"{verb} 0x{far:X}: {where(far, blocks)}")
    if 0x04 <= code <= 0x07:
        out.append(f"translation fault, level {code & 3}: the program's own table has nothing there. The address is wrong")
    elif 0x0C <= code <= 0x0F:
        out.append(f"permission fault, level {code & 3}: the page is there, and this kind of access is not allowed on it")
    elif code == 0x10:
        out.append("external abort: the table let it pass, and the bus or the block answered with an error")
    elif code == 0x21:
        out.append("alignment fault: on device addresses every access has to be aligned. Look for memcpy or memset on a PL address")
    else:
        out.append(f"fault status 0x{code:02X}: see the ESR chapter of the ARM manual")
    return out


@dataclass
class Elf:
    name: str
    core: str                                  # a53 or r5
    loads: list[tuple[int, int]]               # first address, length in memory
    symbols: dict[str, tuple[int, int]]        # address, size


def read_elf(path: Path) -> Elf:
    b = path.read_bytes()
    if b[:4] != b"\x7fELF":
        sys.exit(f"{path} is not an ELF file")
    wide = b[4] == 2
    machine = struct.unpack_from("<H", b, 18)[0]
    core = {183: "a53", 40: "r5"}.get(machine)
    if not core:
        sys.exit(f"{path} is for machine {machine}, which is neither AArch64 nor ARM")
    phoff, shoff = struct.unpack_from("<QQ" if wide else "<II", b, 32 if wide else 28)
    phentsize, phnum, shentsize, shnum = struct.unpack_from("<HHHH", b, 54 if wide else 42)
    loads, symbols = [], {}
    for i in range(phnum):
        h = phoff + i * phentsize
        if wide:
            kind, _, _, _, paddr, _, size = struct.unpack_from("<IIQQQQQ", b, h)
        else:
            kind, _, _, paddr, _, size = struct.unpack_from("<IIIIII", b, h)
        if kind == 1 and size:
            loads.append((paddr, size))
    sections = [struct.unpack_from("<IIQQQQIIQQ" if wide else "<IIIIIIIIII", b, shoff + i * shentsize) for i in range(shnum)]
    for s in sections:
        if s[1] == 2:   # the symbol table
            names = sections[s[6]][4]
            for k in range(s[4], s[4] + s[5], s[9]):
                if wide:
                    name, info, _, _, value, size = struct.unpack_from("<IBBHQQ", b, k)
                else:
                    name, value, size, info, _, _ = struct.unpack_from("<IIIBBH", b, k)
                if info & 15 == 1:   # data objects only
                    symbols[b[names + name:b.index(0, names + name)].decode()] = (value, size)
    return Elf(path.name, core, loads, symbols)


def check_elfs(elfs: list[Elf], buffers: list[str]) -> list[str]:
    """Problems only. An empty list is good news."""
    out, used = [], []
    for e in elfs:
        for first, size in e.loads:
            if e.core == "r5" and first + size <= 0x40000:
                continue   # an R5 program sees its own memory here, and not the DDR
            w = where(first)
            if w.mapping != CACHED:
                out.append(f"{e.name}: loads {size} bytes at 0x{first:X}, which is {w.region}")
            for other, a, n in used:
                if other != e.name and first < a + n and a < first + size:
                    lo, hi = max(first, a), min(first + size, a + n)
                    out.append(f"{e.name} and {other} both use 0x{lo:X} to 0x{hi - 1:X}")
            used.append((e.name, first, size))
    for name in buffers:
        found = [(e, *e.symbols[name]) for e in elfs if name in e.symbols]
        if not found:
            out.append(f"no buffer called {name}")
        for e, addr, size in found:
            line = 64 if e.core == "a53" else 32
            if addr % line:
                out.append(f"{e.name}: {name} starts {addr % line} bytes into a cache line")
            if size % line:
                out.append(f"{e.name}: {name} ends {size % line} bytes into a cache line, and something else may live in the rest")
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="what", required=True)
    hexa = lambda s: int(s, 0)  # noqa: E731
    w, f, e = sub.add_parser("where"), sub.add_parser("fault"), sub.add_parser("elf")
    w.add_argument("address", type=hexa)
    f.add_argument("esr", type=hexa)
    f.add_argument("far", type=hexa, nargs="?", default=0)
    for p in (w, f):
        p.add_argument("--xsa", type=Path)
    e.add_argument("files", type=Path, nargs="+")
    e.add_argument("--buffers", default="")
    a = ap.parse_args(argv)
    blocks = None
    if getattr(a, "xsa", None):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "xsa-check"))
        import xsa_check
        blocks = xsa_check.read(a.xsa).blocks
    if a.what == "where":
        print(f"0x{a.address:X}: {where(a.address, blocks)}")
    elif a.what == "fault":
        print("\n".join(fault(a.esr, a.far, blocks)))
    else:
        elfs = [read_elf(p) for p in a.files]
        for x in elfs:
            print(f"{x.name} ({x.core}): " + ", ".join(f"0x{s:X} to 0x{s + n - 1:X}" for s, n in x.loads))
        problems = check_elfs(elfs, [b for b in a.buffers.split(",") if b])
        print("\n".join(problems) or "no overlap, and every buffer fills whole cache lines")
        sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
