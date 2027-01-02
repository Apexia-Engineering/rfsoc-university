#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 3: what each FIR structure is made of, at 16, 32 and 64 taps.

    pip install yowasp-yosys
    python3 resources.py [taps ...]

Yosys reads the lab's SystemVerilog and counts the arithmetic before it maps
anything to an FPGA, so these are properties of the structure, not of a chip or
a tool. What lands inside DSP slices is up to the synthesis tool: see module 2,
and labs/fir-vivado for the answer on an RFSoC part.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import coeffs

HERE = Path(__file__).resolve().parent
ARCHS = ["fir_direct", "fir_transposed", "fir_systolic", "fir_symmetric"]


def source(arch: str) -> str:
    ref = HERE / "solution" / f"{arch}.sv"
    return (ref if ref.exists() else HERE / "rtl" / f"{arch}.sv").read_text()


def count(report: str, cell: str) -> tuple[int, int]:
    """(how many, total width) of cells like $mul_32 or $sdff_16 in a `stat -width` report."""
    hits = [(int(n), int(w)) for n, w in re.findall(rf"^\s*(\d+)\s+\${cell}_(\d+)\s*$", report, re.M)]
    return sum(n for n, _ in hits), sum(n * w for n, w in hits)


def analyse(taps: int) -> dict[str, tuple[int, int, int, int]]:
    """{structure: (multipliers, adders, register bits, adders in a row)}"""
    exe = shutil.which("yosys") or shutil.which("yowasp-yosys")
    if not exe:
        sys.exit("resources.py needs Yosys: pip install yowasp-yosys")
    _, h = coeffs.design(taps)
    # Yosys cannot import a package in a module header, so its constants become parameters.
    words = ", ".join(f"16'd{int(v) & 0xFFFF}" for v in h[::-1])
    params = f"#(parameter N = {taps}, parameter OUT_W = {coeffs.out_width(h)}, parameter [{16 * taps - 1}:0] H = {{{words}}}) ("
    script = ""
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        for a in ARCHS:
            (d / f"{a}.sv").write_text(re.sub(r"import fir_pkg::\*;\s*\(", params, source(a)))
            # Registers are counted as written; multipliers after equal ones are merged.
            script += (f"read_verilog -sv {a}.sv; hierarchy -top {a}; proc; opt_clean; tee -o {a}.regs stat -width; "
                       f"opt -full; tee -o {a}.ops stat -width; tee -o {a}.path ltp -noff; design -reset; ")
        subprocess.run([exe, "-q", "-p", script], cwd=d, check=True, capture_output=True)
        out = {}
        for a in ARCHS:
            ops = (d / f"{a}.ops").read_text()
            # The longest path with no register in it; one that holds no adder is a lone multiplier.
            row = max(1, len(re.findall(r"\$add\$\d+\)", (d / f"{a}.path").read_text())))
            out[a] = (count(ops, "mul")[0], count(ops, "add")[0], count((d / f"{a}.regs").read_text(), "dff")[1],
                      row)
    return out


def main() -> None:
    sizes = [int(a) for a in sys.argv[1:]] or [16, 32, 64]
    print("taps  structure       multipliers  adders  register bits  adders in a row")
    for taps in sizes:
        for arch, (mul, add, bits, row) in analyse(taps).items():
            print(f"{taps:4d}  {arch:15s} {mul:10d}  {add:6d}  {bits:13d}  {row:15d}")


if __name__ == "__main__":
    main()
