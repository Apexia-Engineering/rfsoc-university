#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Make example cards to try bootsim.py on. Correct headers, random contents: they do not boot.

    python3 make_cards.py build
"""
from __future__ import annotations

import sys
from pathlib import Path

from bootimg import make

PARTS = [("fsbl.elf", 139_416), ("pmufw.elf", 95_948), ("system.bit", 1_000_000), ("bl31.elf", 55_168),
         ("system.dtb", 99_676), ("u-boot.elf", 1_703_048)]


def cards() -> dict[str, dict[str, bytes]]:
    good, golden = make(PARTS, 1), make(PARTS, 2)
    flipped = bytearray(good)
    flipped[0x3C] ^= 0x04                                   # one bit of the FSBL's length
    table = bytearray(good)
    table[0x1100 + 64 * 2] ^= 0x10                          # one bit in the header of partition 2
    return {
        "good": {"BOOT.BIN": good},
        "bad-header": {"BOOT.BIN": bytes(flipped)},
        "bad-header-with-golden": {"BOOT.BIN": bytes(flipped), "BOOT0001.BIN": golden},
        "bad-table-with-golden": {"BOOT.BIN": bytes(table), "BOOT0001.BIN": golden},
        "cut-short-with-golden": {"BOOT.BIN": good[:2_000_000], "BOOT0001.BIN": golden},
        "cut-short-sha-with-golden": {"BOOT.BIN": make(PARTS, 1, sha=True)[:2_000_000], "BOOT0001.BIN": golden},
    }


if __name__ == "__main__":
    for name, files in cards().items():
        folder = Path(sys.argv[1]) / name
        folder.mkdir(parents=True, exist_ok=True)
        for f, b in files.items():
            (folder / f).write_bytes(b)
