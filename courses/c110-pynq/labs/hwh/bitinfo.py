#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Do a .bit and a .hwh belong together? PYNQ does not check, so check.

    python3 bitinfo.py my_overlay.bit            looks for my_overlay.hwh next to it
    python3 bitinfo.py a.bit b.hwh

A .bit file starts with a short text header that Vivado writes: design name, part, date, time. The
.hwh carries the part and a timestamp too. In one build they agree, and the .hwh is a little older,
because Vivado writes it when it generates the block design and the bitstream at the very end.
"""
from __future__ import annotations

import struct
import sys
from datetime import datetime, timedelta
from pathlib import Path
from xml.etree import ElementTree

FIELDS = {b"a": "design", b"b": "part", b"c": "date", b"d": "time"}


def read_bit_header(data: bytes) -> dict[str, str]:
    """design, part, date, time and the number of configuration bytes."""
    at = 2 + struct.unpack(">H", data[:2])[0] + 2  # a fixed preamble, then a two-byte count
    out: dict[str, str] = {}
    while True:
        key = data[at : at + 1]
        if key == b"e":
            out["bytes"] = str(struct.unpack(">I", data[at + 1 : at + 5])[0])
            return out
        if key not in FIELDS:
            raise ValueError("this is not a Vivado .bit file")
        size = struct.unpack(">H", data[at + 1 : at + 3])[0]
        out[FIELDS[key]] = data[at + 3 : at + 3 + size].rstrip(b"\0").decode("ascii")
        at += 3 + size


def compare(bit: dict[str, str], hwh_root: ElementTree.Element) -> list[str]:
    """What is suspicious about this pair, most serious first. Empty means nothing is."""
    out = []
    info = hwh_root.find("SYSTEMINFO")
    want = f"{info.get('DEVICE')}-{info.get('PACKAGE')}{info.get('SPEEDGRADE')}"
    if not bit["part"].startswith(f"{info.get('DEVICE')}-{info.get('PACKAGE')}"):
        out.append(f"different devices: the .bit is for {bit['part']}, the .hwh for {want}")
    elif not bit["part"].startswith(want):
        out.append(f"different speed grades: the .bit is for {bit['part']}, the .hwh for {want}")
    gap = when_bit(bit) - when_hwh(hwh_root)
    if gap < timedelta(0):
        out.append(f"the .hwh is newer than the .bit by {-gap}: the block design changed after this bitstream was built")
    elif gap > timedelta(days=1):
        out.append(f"the .bit is {gap} newer than the .hwh: one build does not take that long. Is the .hwh from an older one?")
    return out


def when_bit(bit: dict[str, str]) -> datetime:
    return datetime.strptime(f"{bit['date']} {bit['time']}", "%Y/%m/%d %H:%M:%S")


def when_hwh(root: ElementTree.Element) -> datetime:
    return datetime.strptime(" ".join(root.get("TIMESTAMP").split()), "%a %b %d %H:%M:%S %Y")


def main(argv: list[str]) -> int:
    bit_path = Path(argv[1])
    hwh_path = Path(argv[2]) if len(argv) > 2 else bit_path.with_suffix(".hwh")
    bit = read_bit_header(bit_path.read_bytes()[:4096])
    root = ElementTree.parse(hwh_path).getroot()
    name, *_, tool = bit["design"].split(";")
    print(f".bit  {bit['part']}  {when_bit(bit)}  {name}, {tool}, {int(bit['bytes']) / 1e6:.1f} MB")
    print(f".hwh  {root.find('SYSTEMINFO').get('DEVICE')}  {when_hwh(root)}  {root.find('SYSTEMINFO').get('NAME')}")
    worries = compare(bit, root)
    print("\n".join("  - " + w for w in worries) or "  they look like one build")
    return len(worries)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
