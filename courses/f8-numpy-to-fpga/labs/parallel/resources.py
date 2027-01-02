# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Count what each version costs, with the open-source synthesizer Yosys.

    python3 resources.py                 all five versions, your fir_par4 included
    python3 resources.py --solution      with the reference fir_par4
    python3 resources.py fir_pipe        one of them

Needs Yosys on your PATH, either `yosys` or `yowasp-yosys` (pip install
yowasp-yosys). The counts are for UltraScale+ cells. They are good for comparing
versions with each other. Vivado will give different totals, and only Vivado can
tell you the clock speed.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path[:0] = [str(LAB), str(LAB.parent)]

import f8lab  # noqa: E402
from designs import DESIGNS  # noqa: E402

GROUPS = {
    "DSP": r"DSP48E2",
    "LUT": r"LUT[1-6]",
    "LUT as memory": r"RAM\w+|SRL\w+",
    "flip-flops": r"FD[RSCP]E",
    "BRAM": r"RAMB\w+",
}


def find_yosys() -> str | None:
    return shutil.which("yosys") or shutil.which("yowasp-yosys")


def count(name: str) -> dict[str, int]:
    """Synthesize one version and group its cells."""
    build = LAB / "build" / "yosys"
    build.mkdir(parents=True, exist_ok=True)
    files = []
    for s in DESIGNS[name][0]:                             # Yosys in a sandbox only sees this folder
        src = f8lab.source(LAB, s)
        shutil.copy(src, build / src.name)
        files.append(src.name)
    script = f"read_verilog -sv {' '.join(files)}; synth_xilinx -family xcup -flatten -top {name} -noiopad -noclkbuf; tee -o {name}.txt stat"
    subprocess.run([find_yosys(), "-q", "-p", script], cwd=build, check=True, stderr=subprocess.DEVNULL)
    cells = re.findall(r"^\s*(\d+)\s+(?:\S+\s+)?([A-Z][A-Z0-9]+)\s*$", (build / f"{name}.txt").read_text(encoding="utf-8"), re.M)
    return {g: sum(int(n) for n, cell in cells if re.fullmatch(p, cell)) for g, p in GROUPS.items()}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*", default=list(DESIGNS))
    ap.add_argument("--solution", action="store_true")
    args = ap.parse_args()
    if args.solution:
        os.environ["F8_SRC"] = "solution"
    if not find_yosys():
        print("Yosys is not installed: pip install yowasp-yosys, then run this again")
        return 0
    print(f"{'':12}" + "".join(f"{g:>15}" for g in GROUPS))
    for name in args.names or list(DESIGNS):
        print(f"{name:12}" + "".join(f"{v:15d}" for v in count(name).values()), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
