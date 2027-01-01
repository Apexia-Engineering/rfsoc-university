#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Open an .xsa and say what is in it, without Vivado. 120 module 14.

    python3 xsa_info.py design.xsa              what it is, when it was built, its address map
    python3 xsa_info.py design.xsa --pynq out   out/design.bit and out/design.hwh, named as PYNQ wants them
    python3 xsa_info.py --stamp 0x5AC31234      decode a USR_ACCESS time stamp

An .xsa is a zip file. Everything here is read from the files Vivado puts in it.
"""
from __future__ import annotations

import argparse
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


@dataclass
class Xsa:
    vivado: str = "?"
    part: str = "?"
    fixed: bool | None = None
    built: str = "?"
    bit: str | None = None
    hwh: str | None = None
    bit_header: dict = field(default_factory=dict)
    hwh_time: str = "?"
    files: list[tuple[str, int]] = field(default_factory=list)
    blocks: list[tuple[str, str]] = field(default_factory=list)
    map: list[tuple[int, int, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def bit_header(data: bytes) -> dict:
    """The fields a .bit file opens with: design name, part, date, time."""
    out, k = {}, 2 + int.from_bytes(data[:2], "big") + 2
    names = {b"a": "design", b"b": "part", b"c": "date", b"d": "time"}
    while data[k:k + 1] in names:
        size = int.from_bytes(data[k + 1:k + 3], "big")
        out[names[data[k:k + 1]]] = data[k + 3:k + 3 + size].rstrip(b"\0").decode("ascii", "replace")
        k += 3 + size
    return out


def read(path: Path) -> Xsa:
    x = Xsa()
    with zipfile.ZipFile(path) as z:
        x.files = [(i.filename, i.file_size) for i in z.infolist()]
        names = [n for n, _ in x.files]
        if "xsa.xml" in names:
            root = ET.fromstring(z.read("xsa.xml"))
            info, dsa = root.find("GenAppInfo"), root.find("DSA")
            if info is not None:
                x.vivado, x.built = info.get("Version", "?"), info.get("TimeStamp", "?")
            if dsa is not None:
                x.fixed = {"true": True, "false": False}.get(dsa.get("Fixed", ""))
        x.bit = next((n for n in names if n.endswith(".bit")), None)
        x.hwh = next((n for n in names if n.endswith(".hwh")), None)
        if x.bit:
            with z.open(x.bit) as f:
                x.bit_header = bit_header(f.read(4096))
        if x.hwh:
            root = ET.fromstring(z.read(x.hwh))
            x.hwh_time = root.get("TIMESTAMP", "?")
            s = root.find("SYSTEMINFO")
            if s is not None:
                x.part = f"{s.get('DEVICE')}-{s.get('PACKAGE')}{s.get('SPEEDGRADE')}"
            x.blocks = [(m.get("FULLNAME", "?").lstrip("/"), m.get("VLNV", "?")) for m in root.iter("MODULE")]
            ranges = {(int(r.get("BASEVALUE"), 16), int(r.get("HIGHVALUE"), 16), r.get("INSTANCE"))
                      for m in root.iter("MODULE") if m.get("MODTYPE") == "zynq_ultra_ps_e" for r in m.iter("MEMRANGE")}
            x.map = sorted(ranges)
    if not x.bit:
        x.warnings.append("no bitstream inside: exported without -include_bit, so PYNQ and XSCT have nothing to load")
    if not x.hwh:
        x.warnings.append("no .hwh inside: PYNQ cannot find your blocks")
    if x.part != "?" and not x.bit_header.get("part", x.part).startswith(x.part):
        x.warnings.append(f"the bitstream is for {x.bit_header['part']}, the block design for {x.part}")
    return x


def describe(path: Path, x: Xsa) -> str:
    kind = {True: "fixed (for software)", False: "extensible (for Vitis acceleration)", None: "not stated"}[x.fixed]
    b = x.bit_header
    out = [f"{path.name}: Vivado {x.vivado}, {x.part}, {kind}",
           f"  exported      {x.built}",
           f"  block design  {x.hwh_time}   {x.hwh or 'none'}",
           f"  bitstream     {b.get('date', '')} {b.get('time', '')}   {x.bit or 'none'}",
           f"  {len(x.files)} files, {sum(s for _, s in x.files) / 1e6:.1f} MB; {len(x.blocks)} blocks; "
           f"{len(x.map)} address ranges seen by the processor"]
    out += [f"    0x{lo:010X} to 0x{hi:010X}  {(hi - lo + 1) // 1024:>8} KiB  {name}" for lo, hi, name in x.map]
    out += [f"  warning: {w}" for w in x.warnings]
    return "\n".join(out)


def for_pynq(path: Path, out: Path) -> list[Path]:
    """PYNQ loads name.bit and then looks for name.hwh beside it. Vivado gives the two different names."""
    x = read(path)
    if not (x.bit and x.hwh):
        raise ValueError(f"{path.name} needs a .bit and a .hwh inside")
    out.mkdir(parents=True, exist_ok=True)
    made = []
    with zipfile.ZipFile(path) as z:
        for name, ext in ((x.bit, ".bit"), (x.hwh, ".hwh")):
            made.append(out / (path.stem + ext))
            made[-1].write_bytes(z.read(name))
    return made


def stamp(word: int) -> datetime:
    """USR_ACCESS with TIMESTAMP: day 5, month 4, year 6 from 2000, hour 5, minute 6, second 6 bits."""
    return datetime(2000 + (word >> 17 & 63), word >> 23 & 15, word >> 27 & 31,
                    word >> 12 & 31, word >> 6 & 63, word & 63)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("xsa", nargs="?", type=Path)
    ap.add_argument("--pynq", type=Path, metavar="FOLDER")
    ap.add_argument("--stamp", type=lambda s: int(s, 0))
    a = ap.parse_args(argv)
    if a.stamp is not None:
        print(stamp(a.stamp).strftime("%d %b %Y %H:%M:%S"))
        return 0
    if not a.xsa:
        ap.error("give an .xsa")
    x = read(a.xsa)
    print(describe(a.xsa, x))
    if a.pynq:
        for p in for_pynq(a.xsa, a.pynq):
            print(f"wrote {p}")
    return 1 if x.warnings else 0


if __name__ == "__main__":
    raise SystemExit(main())
