#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Read what a .bit file says about itself, before you load it.

    python bitinfo.py design.bit
    python bitinfo.py design.bit --part xczu48dr-ffvg1517-1-e      compare with the chip on your board
    python bitinfo.py --times                                      how long a full load takes

A .bit file is a short text header, then the configuration data. The header's
layout is the one PYNQ's parse_bit_header reads. Sizes come from AMD's UG1085,
table "PL Bitstream Length"; port speeds from DS926 at 0.85 V.
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

SYNC = bytes.fromhex("AA995566")
# Uncompressed PL bitstream length in bits, UG1085. Gen 3 and Gen 1 RFSoC parts share one size.
BITS = {"xczu3": 44_549_344, "xczu5": 62_381_536, "xczu7": 154_488_736, "xczu9": 212_086_240,
        **{f"xczu{n}dr": 275_498_848 for n in (21, 25, 27, 28, 29, 39, 43, 46, 47, 48, 49)}}
PORTS = {"JTAG at 15 MHz": 15e6, "JTAG at 25 MHz, the -1 and -2 limit": 25e6, "PCAP, 32 bits at 200 MHz": 32 * 200e6}


class BadFile(Exception):
    """Not a .bit file, or one that was cut short."""


def parse(data: bytes) -> dict:
    """Header fields, plus where the configuration data starts and how long it says it is."""
    try:
        n, = struct.unpack(">H", data[:2])
        pos = 2 + n
        pos += 2
        out: dict = {}
        names = {b"a": "design", b"b": "part", b"c": "date", b"d": "time"}
        while True:
            key = data[pos:pos + 1]
            pos += 1
            if key == b"e":
                out["length"], = struct.unpack(">I", data[pos:pos + 4])
                out["start"] = pos + 4
                break
            if key not in names:
                raise BadFile("this is not a .bit file: no header was found")
            n, = struct.unpack(">H", data[pos:pos + 2])
            out[names[key]] = data[pos + 2:pos + 2 + n].rstrip(b"\0").decode("ascii")
            pos += 2 + n
    except struct.error:
        raise BadFile("the file ends inside its header") from None
    out["present"] = len(data) - out["start"]
    out["sync_at"] = data.find(SYNC, out["start"], out["start"] + 4096) - out["start"]
    fields = out["design"].split(";")
    out["design"] = fields[0]
    out["tool"] = next((f.split("=")[1] for f in fields if f.startswith("Version=")), "unknown")
    return out


def split_part(part: str) -> tuple[str, str, str]:
    """('xczu48dr', 'ffvg1517', '2') from 'xczu48dr-ffvg1517-2-e'."""
    p = part.lower().split("-")
    return p[0], p[1] if len(p) > 1 else "", p[2] if len(p) > 2 else ""


def checks(h: dict, board_part: str = "") -> list[str]:
    """Everything worth stopping for. An empty list is good news."""
    out = []
    if h["present"] != h["length"]:
        out.append(f"the header promises {h['length']:,} bytes of data and the file holds {h['present']:,}: a broken download or copy")
    if h["sync_at"] < 0:
        out.append("no sync word AA995566 near the start: the chip would ignore this data")
    device, package, grade = split_part(h["part"])
    full = BITS.get(device)
    if full and h["length"] * 8 < full:
        out.append(f"{100 * h['length'] * 8 / full:.0f} % of a full {device} bitstream: compressed, or a partial bitstream")
    if board_part:
        bd, bp, bg = split_part(board_part)
        if device != bd:
            out.append(f"built for {device}, the board has {bd}: the chip will refuse it")
        elif package and bp and package != bp:
            out.append(f"built for package {package}, the board has {bp}: it loads, and the pins are in the wrong places")
        if device == bd and grade and bg and grade != bg:
            note = "timing was checked for a faster chip than you have" if grade > bg else "timing was checked for a slower chip, which is safe"
            out.append(f"built for speed grade -{grade}, the board has -{bg}: it loads, and {note}")
    return out


def describe(h: dict) -> str:
    return "\n".join([
        f"design      {h['design']}",
        f"part        {h['part']}",
        f"built       {h['date']} {h['time']} with Vivado {h['tool']}",
        f"data        {h['length']:,} bytes = {h['length'] * 8:,} bits, sync word at byte {h['sync_at']}"])


def times(bits: int) -> str:
    rows = [f"loading {bits:,} bits ({bits / 8e6:.1f} MB), at best:"]
    for name, rate in PORTS.items():
        s = bits / rate
        rows.append(f"  {name:38}{s:8.1f} s" if s >= 1 else f"  {name:38}{s * 1000:8.1f} ms")
    return "\n".join(rows)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file", type=Path, nargs="?")
    p.add_argument("--part", default="", help="the part on your board, as printed on the chip")
    p.add_argument("--times", action="store_true")
    a = p.parse_args()
    if a.times:
        print(times(BITS["xczu48dr"]))
    if a.file:
        try:
            h = parse(a.file.read_bytes())
        except BadFile as e:
            print(f"{a.file.name}: {e}")
            return 1
        print(describe(h))
        found = checks(h, a.part)
        for c in found:
            print(f"CHECK: {c}")
        return 1 if found else 0
    if not a.times:
        p.print_help(sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
