#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Build a root file system small enough to understand: one program and one script.

    python3 mkinitramfs.py --init rootfs/init --busybox downloads/busybox --out initramfs.cpio.gz

An initramfs is a cpio archive in the "newc" format, usually gzipped. The kernel unpacks it into
memory and runs /init. Writing the archive in Python needs no root, not even for /dev/console:
a device node is only an entry with a type and two numbers.
Format: Documentation/driver-api/early-userspace/buffer-format.rst in the kernel source.
"""
from __future__ import annotations

import argparse
import gzip
from pathlib import Path

DIR, FILE, CHAR = 0o040000, 0o100000, 0o020000
Entry = tuple[str, int, bytes, tuple[int, int]]  # name, mode, data, device numbers


def tree(init: bytes, busybox: bytes) -> list[Entry]:
    dirs: list[Entry] = [(d, DIR | 0o755, b"", (0, 0)) for d in ("bin", "dev", "etc", "proc", "sys", "tmp")]
    return dirs + [
        ("dev/console", CHAR | 0o600, b"", (5, 1)),   # init's input and output, if the kernel has a console
        ("dev/null", CHAR | 0o666, b"", (1, 3)),
        ("bin/busybox", FILE | 0o755, busybox, (0, 0)),
        ("init", FILE | 0o755, init, (0, 0)),
    ]


def newc(entries: list[Entry]) -> bytes:
    """Each entry: a 110-byte ASCII header, the name, the data, each padded to 4 bytes."""
    out = bytearray()

    def add(ino: int, name: str, mode: int, data: bytes, dev: tuple[int, int]) -> None:
        raw = name.encode() + b"\0"
        fields = (ino, mode, 0, 0, 2 if mode & DIR and not mode & FILE else 1, 0, len(data),
                  0, 0, dev[0], dev[1], len(raw), 0)
        head = b"070701" + b"".join(b"%08X" % f for f in fields) + raw
        out.extend(head + b"\0" * (-len(head) % 4) + data + b"\0" * (-len(data) % 4))

    for i, (name, mode, data, dev) in enumerate(entries, 1):
        add(i, name, mode, data, dev)
    add(0, "TRAILER!!!", 0, b"", (0, 0))
    return bytes(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Pack an initramfs")
    ap.add_argument("--init", required=True)
    ap.add_argument("--busybox", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    archive = newc(tree(Path(a.init).read_bytes(), Path(a.busybox).read_bytes()))
    packed = gzip.compress(archive, 9, mtime=0)
    Path(a.out).write_bytes(packed)
    print(f"{a.out}: {len(packed) / 1e6:.2f} MB packed, {len(archive) / 1e6:.2f} MB in memory")
