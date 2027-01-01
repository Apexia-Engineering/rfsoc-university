#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Make example boot files with the right structure and made-up contents, so you can practise on
them without AMD tools. They do not boot. The partition sizes are the real ones from a BOOT.BIN
built with AMD's open source bootgen from AMD's published ZCU208 firmware and the bitstream in
Real Digital's RFSoC 4x2 BSP.

    python3 make_example.py build
"""
from __future__ import annotations

import random
import struct
import sys
from pathlib import Path

PARTS = [  # name, core, device, load address, bytes
    ("fsbl.elf", 1, 1, 0xFFFC0000, 139_416),
    ("pmufw.elf", 8, 0, 0xFFDC0000, 95_948),
    ("system.bit", 0, 2, 0xFFFFFFFF, 34_437_356),
    ("bl31.elf", 1, 1, 0xFFFE5000, 55_168),
    ("system.dtb", 1, 1, 0x00100000, 99_676),
    ("u-boot.elf", 1, 1, 0x08000000, 1_703_048),
]


def _words(text: str) -> bytes:
    raw = text.encode() + b"\0"
    raw += b"\0" * (-len(raw) % 4)
    return b"".join(raw[i:i + 4][::-1] for i in range(0, len(raw), 4))


def bootbin(parts, seed: int = 1) -> bytes:
    """A boot header, image headers from 0x900, partition headers from 0x1100, data from 0x2800."""
    rng, head = random.Random(seed), bytearray(0x2800)
    struct.pack_into("<I4s", head, 0x20, 0xAA995566, b"XNLX")
    struct.pack_into("<2I", head, 0x98, 0x8C0, 0x1100)
    struct.pack_into("<4I", head, 0x8C0, 0x01020000, len(parts), 0x1100 // 4, 0x900 // 4)
    body, at = b"", 0x2800
    for i, (name, core, device, load, size) in enumerate(parts):
        ih, ph = 0x900 + 64 * i, 0x1100 + 64 * i
        head[ih + 0x10:ih + 0x10 + len(_words(name))] = _words(name)
        data = rng.randbytes(size) + b"\0" * (-size % 64)
        last = i == len(parts) - 1
        struct.pack_into("<11I", head, ph, -(-size // 4), -(-size // 4), -(-size // 4),
                         0 if last else (ph + 64) // 4, load, 0, load, 0, at // 4,
                         (device << 4) | (core << 8), 1)
        struct.pack_into("<I", head, ph + 0x30, ih // 4)
        body, at = body + data, at + len(data)
    return bytes(head) + body


def fit(images: dict[str, tuple[str, str, bytes]]) -> bytes:
    """A FIT image: {node name: (type, compression, data)} in the flattened device tree format."""
    strings, offsets, out = b"", {}, b""

    def prop(key: str, value: bytes) -> bytes:
        nonlocal strings
        if key not in offsets:
            offsets[key] = len(strings)
            strings += key.encode() + b"\0"
        return struct.pack(">3I", 3, len(value), offsets[key]) + value + b"\0" * (-len(value) % 4)

    def begin(name: str) -> bytes:
        raw = name.encode() + b"\0"
        return struct.pack(">I", 1) + raw + b"\0" * (-len(raw) % 4)

    end = struct.pack(">I", 2)
    out = begin("") + prop("description", b"example FIT\0") + begin("images")
    for name, (kind, compression, data) in images.items():
        out += begin(name) + prop("type", kind.encode() + b"\0") + prop("compression", compression.encode() + b"\0")
        out += prop("data", data) + end
    out += end + end + struct.pack(">I", 9)
    total = 56 + len(out) + len(strings)
    header = struct.pack(">10I", 0xD00DFEED, total, 56, 56 + len(out), 40, 17, 16, 0, len(strings), len(out))
    return header + b"\0" * 16 + out + strings


if __name__ == "__main__":
    here = Path(sys.argv[1] if len(sys.argv) > 1 else "build")
    here.mkdir(exist_ok=True)
    (here / "BOOT.BIN").write_bytes(bootbin(PARTS))
    (here / "BOOT-nobit.BIN").write_bytes(bootbin([p for p in PARTS if p[2] != 2]))
    r = random.Random(2)
    (here / "image.ub").write_bytes(fit({
        "kernel-1": ("kernel", "gzip", r.randbytes(13_684_970)),
        "fdt-system-top.dtb": ("flat_dt", "none", r.randbytes(99_676)),
        "ramdisk-1": ("ramdisk", "none", r.randbytes(1_016_000)),
    }))
