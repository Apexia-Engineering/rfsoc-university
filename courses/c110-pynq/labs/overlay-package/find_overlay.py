#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Which file will Overlay("name.bit") load? The same search PYNQ's Bitstream class makes.

    python3 find_overlay.py capture.bit         on the board: every match, the winner first

PYNQ takes the first match in this order:
  1. the name as a path from the current folder, which for a notebook is the notebook's folder
  2. for PYNQ's own overlays folder, then for every package registered under `pynq.overlays`:
     <folder>/<name>/<name>.bit, then <folder>/<name>.bit
With more than one match it warns and uses the first.
"""
from __future__ import annotations

import importlib.metadata
import importlib.util
import os
import sys
from pathlib import Path


def registered_folders(group: str = "pynq.overlays") -> list[Path]:
    """PYNQ's own folder first, then one folder per entry point."""
    modules = [group] + [e.module for e in importlib.metadata.entry_points(group=group)]
    out = []
    for name in modules:
        try:
            spec = importlib.util.find_spec(name)
        except ModuleNotFoundError:                     # PYNQ itself, on a laptop
            continue
        if spec and spec.submodule_search_locations:
            out.append(Path(next(iter(spec.submodule_search_locations))))
    return out


def matches(name: str, folders: list[Path], cwd: Path | None = None) -> list[Path]:
    """Every file that answers to `name`, in PYNQ's order. matches(...)[0] is what gets loaded."""
    cwd = cwd or Path.cwd()
    if os.path.isabs(name):
        return [Path(name)] if Path(name).is_file() else []
    found = [cwd / name] if (cwd / name).is_file() else []
    stem = os.path.splitext(name)[0]
    for folder in folders:
        found += [p for p in (folder / stem / name, folder / name) if p.is_file()]
    return found


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    found = matches(argv[0], registered_folders())
    if not found:
        print(f"nothing answers to {argv[0]}; Overlay() would raise: Bitstream file {argv[0]} does not exist.")
        return 1
    for k, p in enumerate(found):
        hwh = p.with_suffix(".hwh")
        print(f"{'loads ' if k == 0 else 'hidden'}  {p}  {'with its .hwh' if hwh.is_file() else 'NO .hwh BESIDE IT'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
