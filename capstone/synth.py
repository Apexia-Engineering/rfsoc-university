#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Synthesize spectrum_core with Yosys and print what it uses on an XCZU48DR.

    python3 synth.py            N = 4096
    python3 synth.py --n 64     a quick look

These are Yosys's estimates, useful to see what a change costs. Vivado counts differ, and only
Vivado can tell you whether the design meets timing.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

CAP = Path(__file__).resolve().parent
sys.path.insert(0, str(CAP / "model"))
from make_tables import write_tables  # noqa: E402

DEVICE = {"LUT": 425280, "FF": 850560, "BRAM36": 1080, "DSP": 4272}      # XCZU48DR, AMD DS889
LUT_RAM = {"RAM32M16": 8, "RAM32M": 4, "RAM64M8": 8, "RAM64M": 4}         # LUTs each one takes


def totals(cells: dict[str, int]) -> dict[str, float]:
    shift = sum(n for c, n in cells.items() if c.startswith("SRL"))
    ram = sum(n * LUT_RAM.get(c, 1) for c, n in cells.items() if c.startswith("RAM") and "RAMB" not in c)
    return {
        "LUT": sum(n for c, n in cells.items() if c.startswith("LUT")) + shift + ram,
        "  of which memory": shift + ram,
        "FF": sum(n for c, n in cells.items() if c.startswith("FD")),
        "BRAM36": cells.get("RAMB36E2", 0) + cells.get("RAMB18E2", 0) / 2,
        "DSP": cells.get("DSP48E2", 0),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--n", type=int, default=4096)
    args = ap.parse_args()
    yosys = next((y for y in (os.environ.get("YOSYS"), "yosys", "yowasp-yosys",
                              str(Path(sys.executable).parent / "yowasp-yosys"))
                  if y and shutil.which(y)), None)
    if yosys is None:
        print("Yosys not found: pip install yowasp-yosys, or set YOSYS")
        return 2
    work = CAP / "build" / f"synth_{args.n}"
    write_tables(work, args.n)                  # Yosys reads a file faster than it computes a cosine
    for src in (CAP / "rtl").iterdir():
        shutil.copy(src, work)
    sv = " ".join(sorted(p.name for p in work.glob("*.sv")))
    script = (f"read_verilog -defer -sv -DSPECTRUM_TABLE_FILES {sv}; read_verilog -defer spectrum_core.v; "
              f"hierarchy -top spectrum_core -chparam N {args.n}; "
              "synth_xilinx -family xcup -noiopad -top spectrum_core; "
              "tee -q -o stat.txt stat -hierarchy; flatten; tee -q -o stat.json stat -json")
    subprocess.run([yosys, "-q", "-p", script], cwd=work, check=True)
    cells = json.loads((work / "stat.json").read_text())["design"]["num_cells_by_type"]
    print(f"\nspectrum_core, N = {args.n}: Yosys estimate for the XCZU48DR")
    for name, used in totals(cells).items():
        share = f"{100 * used / DEVICE[name]:6.2f} %" if name in DEVICE else ""
        print(f"  {name:18}{used:>8g}{share:>10}")
    print(f"By module: {work / 'stat.txt'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
