#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Write the window and twiddle tables as $readmemh files, for a tool that cannot fill a ROM
from $cos at elaboration. Define SPECTRUM_TABLE_FILES and put the files where the tool looks:
the folder a simulator runs in, or the sources of a Vivado project.

    python3 make_tables.py build/tables            tables for N = 4096
    python3 make_tables.py build/tables --n 64
"""
from __future__ import annotations

import argparse
from pathlib import Path

import spectrum_model as model


def write_tables(folder: Path, n: int) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    out = [folder / f"hann{n:04d}.mem"]
    out[0].write_text("".join(f"{w:04x}\n" for w in model.hann(n)), encoding="ascii")
    block = n
    while block >= 8:                       # the last two stages need no table
        re, im = model.twiddles(block)
        path = folder / f"tw{block:04d}.mem"
        path.write_text("".join(f"{(int(b) & 0x3FFFF) << 18 | (int(a) & 0x3FFFF):09x}\n"
                                for a, b in zip(re, im)), encoding="ascii")
        out.append(path)
        block //= 2
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("folder", type=Path)
    ap.add_argument("--n", type=int, default=model.NFFT, help="FFT length (default 4096)")
    args = ap.parse_args()
    files = write_tables(args.folder, args.n)
    print(f"{len(files)} tables for N = {args.n} in {args.folder}")
