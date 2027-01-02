#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Count what is inside a folder of VHDL written by HDL Coder.

    python3 inventory.py                         the fetched spectrum analyzer
    python3 inventory.py some/other/hdlsrc       your own generated code
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

LAB = Path(__file__).resolve().parent
DESIGN = LAB / "rfsoc_sam/boards/ip/iprepo/SpectrumAnalyser_v1_1/hdl/vhdl"


def read(folder: Path) -> dict[str, str]:
    """Entity name -> source. HDL Coder writes one entity per file and names the file after it."""
    return {p.stem: p.read_text(encoding="latin-1") for p in sorted(folder.glob("*.vhd"))}


def closure(files: dict[str, str], top: str) -> list[str]:
    """top and every entity under it, each once."""
    seen: list[str] = []
    todo = [top]
    while todo:
        name = todo.pop()
        if name in seen or name not in files:
            continue
        seen.append(name)
        todo += re.findall(r"USE ENTITY work\.(\w+)\(rtl\)", files[name])
    return seen


def instances(files: dict[str, str], top: str) -> Counter:
    """How many copies of each entity exist once the design is built, top included."""
    total = Counter({top: 1})
    for name in re.findall(r"^\s*\w+\s*:\s*(\w+)\s*\n\s*(?:GENERIC|PORT) MAP", files.get(top, ""), re.M):
        if name in files:
            total += instances(files, name)
    return total


def multipliers(source: str) -> list[tuple[int, int]]:
    """The input widths of every signed or unsigned product in one file."""
    width = {m[1].lower(): int(m[2]) + 1 for m in
             re.finditer(r"SIGNAL\s+(\w+)\s*:\s*(?:un)?signed\((\d+) DOWNTO 0\)", source, re.I)}
    out = []
    for a, b in re.findall(r"<=\s*(\w+)\s*\*\s*(\w+)\s*;", source):
        if a.lower() in width and b.lower() in width:
            out.append((width[a.lower()], width[b.lower()]))
    return out


def enable_drivers(files: dict[str, str]) -> list[str]:
    """Where the clock enables come from: every line that assigns a signal named enb..."""
    return [f"{name}: {line.strip()}" for name, text in files.items()
            for line in re.findall(r"^\s*enb\w*\s*<=.*;$", text, re.M)]


def main(argv: list[str]) -> int:
    folder = Path(argv[0]) if argv else DESIGN
    files = read(folder)
    if not files:
        print(f"no VHDL in {folder}. Run `make fetch` first.")
        return 1
    lines = sum(t.count("\n") for t in files.values())
    processes = sum(len(re.findall(r"^\s*\w+\s*:\s*PROCESS\b", t, re.M)) for t in files.values())
    print(f"{len(files)} files, {lines} lines, {processes} processes")
    ffts = sorted((f for f in files if re.search(r"FFT_HDL_Optimized_\d+$", f)), key=lambda f: int(f.split("_")[-1]))
    for top in ffts:
        under = closure(files, top)
        pairs = [p for name, n in instances(files, top).items() for p in multipliers(files[name]) * n]
        widest = max(pairs)
        fit = sum(1 for a, b in pairs if max(a, b) <= 27 and min(a, b) <= 18)
        print(f"  {top.split('_')[-1]:>5}-point FFT: {len(under)} files, "
              f"{sum(files[n].count(chr(10)) for n in under)} lines, {len(pairs)} multipliers, "
              f"widest {widest[0]} x {widest[1]} bits, {fit} fit one DSP48E2 each")
    for line in enable_drivers(files):
        print(f"  {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
