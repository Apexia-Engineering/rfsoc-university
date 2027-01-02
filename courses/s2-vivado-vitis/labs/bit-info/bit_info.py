# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Ask a .bit file what it is for, before you send it to a board.

    python3 bit_info.py design.bit
    python3 bit_info.py design.bit --want xczu48dr              stop with an error if it is for another chip
    python3 bit_info.py design.bit --want xczu48dr-ffvg1517     or for another package

A .bit file starts with a short text header that Vivado wrote: the design's name, its settings, the
part, and the date. After it come the bits for the chip, and near the start of those is the 32-bit
IDCODE of the device that may load them. The chip compares that number with its own. Neither the
header nor the IDCODE can tell you whether the design suits your board: two boards with the same
chip wire its pins to different things.
"""
from __future__ import annotations

import argparse
import re
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path

# Length of a full, uncompressed bitstream in bits: AMD UG1085, PL Bitstream, Table 1.
# The second number is the IDCODE inside the bitstream, without its revision digit. It belongs to the
# programmable logic and is not the one a JTAG scan shows, which belongs to the processor side.
# AMD's tables do not list it, so these three were read from published RFSoC bitstreams.
DEVICES: dict[str, tuple[int, int | None]] = {
    "xczu1": (23_764_960, None), "xczu3": (44_549_344, None), "xczu7": (154_488_736, None),
    "xczu28dr": (275_498_848, 0x4A82093), "xczu48dr": (275_498_848, 0x4AA5093),
    "xczu49dr": (275_498_848, 0x4AA8093),
}
WRITE_IDCODE = bytes.fromhex("30018001")  # configuration packet: write one word to the IDCODE register
SYNC = bytes.fromhex("AA995566")


@dataclass
class Bit:
    design: str
    options: dict[str, str] = field(default_factory=dict)
    part: str = ""
    date: str = ""
    time: str = ""
    data_bytes: int = 0
    idcode: int | None = None


def read_bit(blob: bytes) -> Bit:
    """Parse the header fields a, b, c, d and e, then look for the IDCODE in the first part of the data."""
    if blob[:2] != b"\x00\x09":
        raise ValueError("this does not start like a .bit file (a .bin file has no header at all)")
    pos, text = 13, {}
    while blob[pos : pos + 1] in (b"a", b"b", b"c", b"d"):
        key, size = blob[pos : pos + 1].decode(), struct.unpack(">H", blob[pos + 1 : pos + 3])[0]
        text[key] = blob[pos + 3 : pos + 3 + size].rstrip(b"\0").decode("ascii", "replace")
        pos += 3 + size
    if blob[pos : pos + 1] != b"e" or set(text) != set("abcd"):
        raise ValueError("the header is damaged")
    size = struct.unpack(">I", blob[pos + 1 : pos + 5])[0]
    data = blob[pos + 5 :]
    if len(data) < size:
        raise ValueError(f"the header promises {size} bytes of data and the file has {len(data)}: it was cut short")
    name, *rest = text["a"].split(";")
    options = dict(r.split("=", 1) for r in rest if "=" in r)
    start = data.find(SYNC, 0, 4096)
    at = data.find(WRITE_IDCODE, start, start + 4096) if start >= 0 else -1
    idcode = struct.unpack(">I", data[at + 4 : at + 8])[0] if at >= 0 else None
    return Bit(name, options, text["b"], text["c"], text["d"], size, idcode)


def device_of(part: str) -> str:
    """xczu48dr-ffvg1517-2-e or 48drffvg1517 -> the key in DEVICES, or an empty string."""
    m = re.match(r"(?:xc)?zu(\d+)(dr)?", part.lower())
    key = f"xczu{m[1]}{m[2] or ''}" if m else ""
    return key if key in DEVICES else ""


def describe(b: Bit, want: str = "") -> tuple[list[str], int]:
    bad = 0
    out = [
        f"design   {b.design}",
        f"part     {b.part}",
        f"built    {b.date} {b.time} with Vivado {b.options.get('Version', 'unknown')}",
        f"user ID  {b.options.get('UserID', 'not given')}",
        f"data     {b.data_bytes:,} bytes",
    ]
    dev = device_of(b.part)
    if dev:
        bits, ident = DEVICES[dev]
        full = bits / 8
        kind = "compressed" if b.options.get("COMPRESS", "").upper() == "TRUE" else "not compressed"
        out.append(f"         {100 * b.data_bytes / full:.1f} % of a full {dev} bitstream ({full:,.0f} bytes), marked {kind}")
        if b.idcode is not None and ident is not None:
            same = (b.idcode & 0x0FFFFFFF) == ident
            out.append(f"IDCODE   {b.idcode:08X}, {'as in other bitstreams for' if same else 'NOT the one of'} {dev}")
            bad += not same
    elif b.idcode is not None:
        out.append(f"IDCODE   {b.idcode:08X}, a device this script does not know")
    package = re.search(r"-([a-z]{4}\d+)", want.lower())
    if want and (device_of(b.part) != device_of(want) or (package and package[1] not in b.part.lower())):
        out.append(f"PROBLEM: this is for {b.part}, and you want {want}")
        bad += 1
    return out, bad


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", type=Path)
    ap.add_argument("--want", default="", help="the chip on your board, such as xczu48dr or xczu48dr-ffvg1517")
    args = ap.parse_args()
    try:
        out, bad = describe(read_bit(args.file.read_bytes()), args.want)
    except ValueError as e:
        print(f"PROBLEM: {e}")
        return 1
    print("\n".join(out))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
