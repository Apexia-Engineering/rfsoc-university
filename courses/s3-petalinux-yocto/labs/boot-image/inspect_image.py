#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Look inside the files a Zynq UltraScale+ board boots from, and say if they look right.

    python3 inspect_image.py BOOT.BIN image.ub system.bit design.xsa

BOOT.BIN is a boot header, then a table of partitions, then the partitions: FSBL, PMU firmware,
bitstream, TF-A, device tree and U-Boot. image.ub is a FIT image: a device tree whose properties
hold the kernel. The BOOT.BIN field offsets are the ones AMD's open source bootgen prints with
`bootgen -arch zynqmp -read BOOT.BIN`, and UG1283 documents them.
"""
from __future__ import annotations

import io
import struct
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fdt  # noqa: E402

WIDTH_DETECT, IMAGE_ID = 0xAA995566, b"XNLX"
MB = 1e6
CORES = {0: "-", 1: "a53-0", 2: "a53-1", 3: "a53-2", 4: "a53-3", 5: "r5-0", 6: "r5-1", 7: "r5-lockstep", 8: "pmu"}
DEVICES = {0: "-", 1: "PS", 2: "PL"}


def u32(b: bytes, at: int) -> int:
    return struct.unpack_from("<I", b, at)[0]


def image_name(b: bytes, header: int) -> str:
    """Names are stored as big-endian words of four letters, at 0x10 in the image header."""
    raw = b"".join(b[i:i + 4][::-1] for i in range(header + 0x10, min(header + 0x50, len(b)), 4))
    return raw.split(b"\0")[0].decode("ascii", "replace")


def read_bootbin(b: bytes) -> list[dict]:
    """The partitions of a Zynq UltraScale+ BOOT.BIN, in order. Offsets in the headers are words."""
    if len(b) < 0xC0 or u32(b, 0x20) != WIDTH_DETECT or b[0x24:0x28] != IMAGE_ID:
        raise ValueError("not a Zynq UltraScale+ BOOT.BIN: no boot header")
    names, parts, at, seen = {}, [], u32(b, 0x9C), 0
    while at and at + 64 <= len(b) and seen < 64:
        attributes, start, length = u32(b, at + 0x24), u32(b, at + 0x20) * 4, u32(b, at + 0x08) * 4
        header = u32(b, at + 0x30) * 4
        name = names.setdefault(header, image_name(b, header))
        parts.append({
            "name": name, "offset": start, "bytes": length,
            "device": DEVICES.get((attributes >> 4) & 7, "-"), "core": CORES.get((attributes >> 8) & 15, "?"),
            "load": u32(b, at + 0x18) | (u32(b, at + 0x1C) << 32),
            "whole": start + length <= len(b),
        })
        at, seen = u32(b, at + 0x0C) * 4, seen + 1
    return parts


def judge_bootbin(parts: list[dict], size: int) -> list[str]:
    says = []
    if not all(p["whole"] for p in parts):
        says.append("WRONG  the file ends before its last partition does: a cut-short copy.")
    if not any(p["core"] == "pmu" for p in parts):
        says.append("CHECK  no partition for the PMU. Firmware given as [pmufw_image] sits inside the first "
                    "partition; with neither, TF-A stops on its Platform Management check.")
    bits = [p for p in parts if p["device"] == "PL"]
    if not bits:
        says.append("CHECK  no bitstream. DONE stays off until Linux or U-Boot loads one. Right for an "
                    "FPGA manager build, wrong if your design should be there at power-on.")
    for p in bits:
        says.append(f"OK     bitstream, {p['bytes'] / MB:.1f} MB"
                    + (" (compressed: a full one for this chip is 34.4 MB)" if p["bytes"] < 30 * MB else ""))
    if not any("u-boot" in p["name"].lower() for p in parts):
        says.append("CHECK  no U-Boot, so nothing here can load Linux from the card.")
    return says


def read_bit(b: bytes) -> dict:
    """Design name, part and length from a .bit file's header (fields a to e)."""
    at, out = 13, {}
    if b[:2] != b"\x00\x09":
        raise ValueError("not a .bit file")
    for key in "abcd":
        if b[at:at + 1] != key.encode():
            raise ValueError("not a .bit file")
        n = struct.unpack_from(">H", b, at + 1)[0]
        out[key] = b[at + 3:at + 3 + n].rstrip(b"\0").decode("ascii", "replace")
        at += 3 + n
    out["bytes"] = struct.unpack_from(">I", b, at + 1)[0]
    return out


def describe(name: str, b: bytes) -> list[str]:
    lines = [f"{name}: {len(b):,} bytes ({len(b) / MB:.1f} MB)"]
    if b[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            bits = [i for i in z.infolist() if i.filename.endswith(".bit")]
            hwh = [i.filename for i in z.infolist() if i.filename.endswith(".hwh")]
            lines.append(f"  an XSA: {len(z.infolist())} files, hardware handoff {', '.join(hwh) or 'missing'}")
            for i in bits:
                info = read_bit(z.read(i))
                lines.append(f"  OK     bitstream {i.filename}, {info['bytes'] / MB:.1f} MB for {info['b']}")
            if not bits:
                lines.append("  CHECK  no bitstream inside: exported without 'Include bitstream'.")
        return lines
    if b[:2] == b"\x00\x09":
        info = read_bit(b)
        return lines + [f"  a bitstream for {info['b']}, {info['bytes'] / MB:.1f} MB, design {info['a'].split(';')[0]}, {info['c']}"]
    if b[:4] == struct.pack(">I", fdt.MAGIC):
        root = fdt.parse(b)
        images = root.find("/images")
        if images is None:
            return lines + [f"  a device tree for {root.text('model') or 'an unnamed board'}"]
        kinds = []
        for n in images.children.values():
            size = len(n.props.get("data", b"")) or (n.cells("data-size") or [0])[0]
            kinds.append(n.text("type"))
            lines.append(f"  {n.name:<28} {n.text('type'):<9} {n.text('compression') or 'none':<5} {size / MB:8.2f} MB")
        if "kernel" not in kinds:
            lines.append("  WRONG  a FIT image with no kernel in it.")
        return lines
    parts = read_bootbin(b)
    for p in parts:
        where = p["device"] if p["device"] == "PL" else p["core"]
        lines.append(f"  {p['name']:<28} {where:<6} {p['bytes'] / MB:8.3f} MB at 0x{p['offset']:07x}")
    return lines + ["  " + s for s in judge_bootbin(parts, len(b))]


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    bad = False
    for f in sys.argv[1:]:
        try:
            out = describe(Path(f).name, Path(f).read_bytes())
        except (ValueError, struct.error) as e:
            out = [f"{Path(f).name}: WRONG  {e}"]
        bad |= any("WRONG" in line for line in out)
        print("\n".join(out))
    sys.exit(bad)
