#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Count DSP slices, LUTs and flip-flops of cfir and farrow with Yosys, for UltraScale+.

    pip install yowasp-yosys
    python3 resources.py

Yosys is not Vivado: trust the DSP counts, and read the rest as a first estimate.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

LAB = Path(__file__).resolve().parent
RTL, SOL = LAB / "rtl", LAB / "solution"
DESIGNS = {
    "cfir": [RTL / "cfir.sv"],
    "farrow": [RTL / "farrow_pkg.sv", RTL / "farrow_branches.sv", SOL / "farrow_horner.sv", RTL / "farrow.sv"],
}


def count(top: str, files: list[Path]) -> dict[str, int]:
    exe = shutil.which("yowasp-yosys") or shutil.which("yosys") or str(Path(sys.executable).parent / "yowasp-yosys")
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "stat.json"
        script = (f"read_verilog -sv {' '.join(map(str, files))}; synth_xilinx -family xcup -top {top} -flatten; "
                  f"tee -o {out} stat -json")
        subprocess.run([exe, "-q", "-p", script], check=True)
        cells = json.loads(out.read_text())["design"]["num_cells_by_type"]
    total = {"DSP": 0, "LUT": 0, "FF": 0}
    for name, n in cells.items():
        if name.startswith("DSP48"):
            total["DSP"] += n
        elif re.fullmatch(r"LUT\d", name):
            total["LUT"] += n
        elif re.fullmatch(r"FD[RSCP]E", name):
            total["FF"] += n
    return total


if __name__ == "__main__":
    for top, files in DESIGNS.items():
        r = count(top, files)
        print(f"{top:8s}{r['DSP']:5d} DSP{r['LUT']:7d} LUT{r['FF']:7d} FF")
