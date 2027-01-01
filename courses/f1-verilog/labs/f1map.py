# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What a module becomes on an UltraScale+ part, primitive by primitive, from Yosys.

f1lab.cost() gives the totals. This file keeps the names of the primitives, which is what you need
when the question is which kind of memory a tool picked.

    cells(files, top, {"DEPTH": 512})  ->  Counter({'RAMB18E2': 1, 'FDRE': 16, ...}), or None without Yosys
    memory_luts(cells)                 ->  LUTs used as distributed RAM
    gates(file, top, "build/gates.v")  ->  the same module as simple gates, to simulate beside the code
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

# LUTs each distributed RAM primitive takes (AMD UG574 and UG974: one LUT holds 64 bits, and a
# dual-port bit is stored twice; the octal primitives fill all eight LUTs of a CLB).
LUTS_PER_RAM = {
    "RAM32X1S": 1, "RAM32X1D": 2, "RAM32M": 4, "RAM32M16": 8,
    "RAM64X1S": 1, "RAM64X1D": 2, "RAM64M": 4, "RAM64M8": 8,
    "RAM128X1S": 2, "RAM128X1D": 4, "RAM256X1S": 4, "RAM256X1D": 8, "RAM512X1S": 8,
}


def find_yosys() -> str | None:
    beside = Path(sys.executable).with_name("yowasp-yosys")
    return shutil.which("yowasp-yosys") or shutil.which("yosys") or (str(beside) if beside.exists() else None)


def cells(files: list[Path], top: str, parameters: dict | None = None) -> Counter | None:
    """Synthesize `top` and count every primitive. None when Yosys is not installed."""
    tool = find_yosys()
    if tool is None:
        return None
    sets = " ".join(f"-set {k} {v}" for k, v in (parameters or {}).items())
    scratch = Path.cwd() / "build"
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch, prefix="yosys-") as tmp:
        report = Path(tmp).relative_to(Path.cwd()) / "stat.json"
        script = (
            f"read_verilog -sv {' '.join(os.path.relpath(f) for f in files)}; "
            + (f"chparam {sets} {top}; " if sets else "")
            + f"synth_xilinx -family xcup -flatten -noiopad -top {top}; tee -q -o {report.as_posix()} stat -json"
        )
        r = subprocess.run([tool, "-q", "-p", script], capture_output=True, text=True)
        if r.returncode != 0:
            said = [line for line in (r.stdout + r.stderr).splitlines() if "ERROR" in line]
            raise RuntimeError(f"Yosys could not synthesize {top}: " + " ".join(said[:1]))
        design = json.loads(report.read_text(encoding="utf-8"))["design"]
    return Counter(design.get("num_cells_by_type", {}))


def memory_luts(c: Counter) -> int:
    return sum(LUTS_PER_RAM.get(name, 0) * n for name, n in c.items())


def logic_luts(c: Counter) -> int:
    return sum(n for name, n in c.items() if name.startswith("LUT") or name == "INV")


def flops(c: Counter) -> int:
    return sum(n for name, n in c.items() if name in ("FDRE", "FDSE", "FDCE", "FDPE"))


def block_rams(c: Counter) -> float:
    """In RAMB36 units, the way Vivado counts block RAM tiles: a RAMB18 is half of one."""
    return c["RAMB36E2"] + c["RAMB18E2"] / 2


def gates(file: Path, top: str, out: Path) -> None:
    """Write `top` as a netlist of simple gates, in a module called <top>_gates."""
    tool = find_yosys()
    if tool is None:
        sys.exit("Yosys is not installed. In the course's virtual environment: pip install yowasp-yosys")
    out.parent.mkdir(exist_ok=True)
    script = f"read_verilog -sv {os.path.relpath(file)}; synth -top {top}; rename {top} {top}_gates; write_verilog -noattr {os.path.relpath(out)}"
    subprocess.run([tool, "-q", "-p", script], check=True)
