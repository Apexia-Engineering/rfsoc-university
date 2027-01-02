#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Register words for the model: the plan of the RFSoC 4x2, and zeros everywhere else.

    python3 plan_files.py build        writes build/lmk.txt and build/lmx.txt

Do not send these to a board. A real chip needs every register that TICS Pro exports. On the
board, use the files of the PYNQ installation, as in 110 module 8.
"""
from __future__ import annotations

import sys
from pathlib import Path


def lmk() -> list[int]:
    """160 MHz / 25 x 2 x 192 = 2457.6 MHz, output 0 divides by 10: 245.76 MHz."""
    regs = [(0x000, 0x90), (0x000, 0x10), (0x100, 0x6A), (0x15F, 0x0B), (0x160, 0x00), (0x161, 0x19),
            (0x162, 0x44), (0x166, 0x00), (0x167, 0x00), (0x168, 0xC0), (0x16E, 0x13)]
    return [a << 8 | d for a, d in regs]


def lmx() -> list[int]:
    """245.76 MHz / 10 x 320 / 16 = 491.52 MHz. R112 first, R0 last, as TI asks."""
    fields = {0: 0x241C, 9: 0x0604, 10: 0x10D8, 11: 0x00A8, 12: 0x5001, 36: 0x0140, 75: 0x0940}
    return [r << 16 | fields.get(r, 0) for r in range(112, -1, -1)]


def write(folder: Path) -> tuple[Path, Path]:
    out = []
    for name, words in (("lmk.txt", lmk()), ("lmx.txt", lmx())):
        out.append(folder / name)
        out[-1].write_text("".join(f"0x{w:06X}\n" for w in words), encoding="ascii")
    return out[0], out[1]


if __name__ == "__main__":
    write(Path(sys.argv[1]))
