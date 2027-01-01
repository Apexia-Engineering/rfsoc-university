# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The headers of a Zynq UltraScale+ BOOT.BIN: read them, check their checksums, make small ones.

Layout from AMD UG1283. The checksums and offsets were compared with files that AMD's open source
bootgen made. All numbers are little-endian 32-bit words, and offsets inside the headers that
count words are marked (W).

    0x0000  boot header            0x20 0xAA995566, 0x24 "XLNX", 0x48 checksum of 0x20 to 0x47
    0x08C0  image header table     how many partitions, and its own checksum
    0x1100  partition headers      64 bytes each, chained by (W) offsets, each with a checksum
"""
from __future__ import annotations

import random
import struct
from dataclasses import dataclass

WIDTH, XLNX = 0xAA995566, 0x584C4E58
PARTITION_HEADERS, IMAGE_TABLE, DATA = 0x1100, 0x8C0, 0x2800


def word(b: bytes, at: int) -> int:
    return struct.unpack_from("<I", b, at)[0]


def checksum(words) -> int:
    """All three headers use the same one: add the words up in 32 bits, then flip every bit."""
    return ~sum(words) & 0xFFFFFFFF


def words(b: bytes, at: int, count: int) -> list[int]:
    return list(struct.unpack_from(f"<{count}I", b, at))


@dataclass
class Partition:
    name: str
    start: int                      # byte offset in the file
    size: int
    header_ok: bool
    sha: bool                       # has a SHA-3 checksum over its data: [checksum=sha3]


def rom_error(b: bytes) -> int:
    """What the boot ROM would write down about this file: 0 if it accepts the header.
    Codes from AMD UG1085, CSU BootROM Error Codes."""
    if len(b) < 0xB8 or word(b, 0x24) != XLNX or word(b, 0x20) != WIDTH:
        return 0x30
    if checksum(words(b, 0x20, 10)) != word(b, 0x48):
        return 0x31
    return 0


def partitions(b: bytes) -> list[Partition]:
    """The partition table, in load order. Number 0 is the FSBL."""
    out, at, names = [], word(b, 0x9C), {}
    while at and at + 64 <= len(b) and len(out) < 32:
        w = words(b, at, 16)
        image = w[12] * 4                                       # (W) the image header it belongs to
        raw = b"".join(b[i:i + 4][::-1] for i in range(image + 16, min(image + 64, len(b)), 4))
        names[image] = raw.split(b"\0")[0].decode("ascii", "replace")
        out.append(Partition(names[image], w[8] * 4, w[0] * 4, checksum(w[:15]) == w[15], bool(w[9] >> 12 & 7)))
        at = w[3] * 4                                           # (W) the next one, 0 at the end
    return out


def make(parts: list[tuple[str, int]], seed: int = 1, sha: bool = False) -> bytes:
    """A file with correct headers and random contents. It does not boot."""
    rng, head, body = random.Random(seed), bytearray(DATA), b""
    fsbl = parts[0][1]
    struct.pack_into("<10I", head, 0x20, WIDTH, XLNX, 0, 0xFFFC0000, DATA, 0, 0, fsbl, fsbl, 0x800)
    struct.pack_into("<I", head, 0x48, checksum(words(head, 0x20, 10)))
    struct.pack_into("<2I", head, 0x98, IMAGE_TABLE, PARTITION_HEADERS)
    struct.pack_into("<4I", head, IMAGE_TABLE, 0x01020000, len(parts), PARTITION_HEADERS // 4, 0x900 // 4)
    struct.pack_into("<I", head, IMAGE_TABLE + 60, checksum(words(head, IMAGE_TABLE, 15)))
    for i, (name, size) in enumerate(parts):
        ih, ph = 0x900 + 64 * i, PARTITION_HEADERS + 64 * i
        raw = name.encode() + b"\0" * (4 - len(name) % 4)
        head[ih + 16:ih + 16 + len(raw)] = b"".join(raw[k:k + 4][::-1] for k in range(0, len(raw), 4))
        n, last = size // 4, i == len(parts) - 1
        w = [n, n, n, 0 if last else (ph + 64) // 4, 0, 0, 0, 0, (DATA + len(body)) // 4,
             (3 << 12 if sha and i else 0) | 1 << 8 | (2 if name.endswith(".bit") else 1) << 4, 1, 0, ih // 4, 0, i]
        struct.pack_into("<16I", head, ph, *w, checksum(w))
        body += rng.randbytes(size) + b"\0" * (-size % 64)
    return bytes(head) + body
