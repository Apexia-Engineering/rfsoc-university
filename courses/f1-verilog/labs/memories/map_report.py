#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Synthesize memories with Yosys and say what each one became.

    python3 map_report.py             your sample_buffer, at 1024 x 16
    python3 map_report.py styles      every coding style in styles/, at 512 x 16 (the last one at 64 x 16)
    python3 map_report.py depths      one style, sp_read_first, from 16 to 4096 words
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent))
import f1map  # noqa: E402

STYLES = ["sp_read_first", "sp_write_first", "reset_output", "two_read_ports", "addr_register", "async_read"]


def row(name: str, files: list[Path], top: str, parameters: dict) -> None:
    c = f1map.cells(files, top, parameters)
    if c is None:
        sys.exit("map: Yosys is not installed. In the course's virtual environment: pip install yowasp-yosys")
    print(f"{name:<16} {f1map.block_rams(c):>9g} {f1map.memory_luts(c):>12} {f1map.logic_luts(c):>11} {f1map.flops(c):>11}", flush=True)


def main() -> int:
    os.chdir(LAB)
    what = sys.argv[1] if len(sys.argv) > 1 else "mine"
    print(f"{'':<16} {'block RAM':>9} {'LUTs as RAM':>12} {'LUTs, logic':>11} {'flip-flops':>11}")
    if what == "styles":
        for s in STYLES:
            row(s, [LAB / "styles" / f"{s}.sv"], s, {"DEPTH": 512, "W": 16})
        # Only 64 words: every bit becomes a flip-flop, and at 512 words Yosys needs many minutes.
        row("clear_on_reset*", [LAB / "styles" / "clear_on_reset.sv"], "clear_on_reset", {"DEPTH": 64, "W": 16})
        print("* 64 x 16, an eighth of the others")
    elif what == "depths":
        for d in (16, 32, 64, 128, 256, 512, 1024, 2048, 4096):
            row(f"{d} x 16", [LAB / "styles" / "sp_read_first.sv"], "sp_read_first", {"DEPTH": d, "W": 16})
    else:
        import f1lab

        path = f1lab.source(LAB, "sample_buffer.sv")
        row("sample_buffer", [path], "sample_buffer", {"DEPTH": 1024, "W": 16})
    return 0


if __name__ == "__main__":
    sys.exit(main())
