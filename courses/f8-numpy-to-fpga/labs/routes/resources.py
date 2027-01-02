# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Synthesize the hand-written and the generated filter with Yosys and compare the cells.

    python3 resources.py        needs yosys or yowasp-yosys on your PATH
"""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

LAB = Path(__file__).resolve().parent
ROUTES = {"by hand": LAB.parent / "two-bugs/solution/smooth3.sv", "Amaranth": LAB / "rtl/smooth3_amaranth.v"}


def main() -> None:
    yosys = shutil.which("yosys") or shutil.which("yowasp-yosys")
    if not yosys:
        print("Yosys is not installed: pip install yowasp-yosys, then run this again")
        return
    build = LAB / "build" / "yosys"
    build.mkdir(parents=True, exist_ok=True)
    print(f"{'':12}{'LUT':>8}{'flip-flops':>12}{'DSP':>6}")
    for name, src in ROUTES.items():
        shutil.copy(src, build / src.name)
        out = f"{src.stem}.txt"
        script = f"read_verilog -sv {src.name}; synth_xilinx -family xcup -flatten -top smooth3 -noiopad -noclkbuf; tee -o {out} stat"
        subprocess.run([yosys, "-q", "-p", script], cwd=build, check=True, stderr=subprocess.DEVNULL)
        cells = re.findall(r"^\s*(\d+)\s+(?:\S+\s+)?([A-Z][A-Z0-9]+)\s*$", (build / out).read_text(encoding="utf-8"), re.M)
        count = [sum(int(n) for n, c in cells if re.fullmatch(p, c)) for p in (r"LUT[1-6]", r"FD[RSCP]E", r"DSP48E2")]
        print(f"{name:12}{count[0]:8d}{count[1]:12d}{count[2]:6d}")


if __name__ == "__main__":
    main()
