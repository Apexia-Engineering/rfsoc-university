#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 2: what Yosys puts inside a DSP slice, and how many slices a multiply takes.

    pip install yowasp-yosys
    python3 packing.py            both tables
    python3 packing.py --sizes    only the slice count against operand width

Yosys packs registers, the pre-adder and the accumulator into the 7 series
DSP48E1. For UltraScale+ it maps only the multiplier into the DSP48E2 and builds
the rest from LUTs and flip-flops. The first table therefore uses the 7 series
target, with inputs that fit its 25-bit port; the registers have the same names
in both slices. For a real UltraScale+ answer, synthesize the lab's own files in
Vivado. Multiplier counts are right for both, which is what the second table uses.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MAC = """module top(input clk, input signed [23:0] a, input signed [23:0] d,
  input signed [17:0] b, input first, output reg signed [47:0] p);
  reg signed [23:0] a1, d1; reg signed [24:0] ad; reg signed [17:0] b1, b2;
  reg signed [42:0] m; reg [2:0] f;
  always @(posedge clk) begin f <= {f[1:0], first}; BODY end
endmodule
"""
CASES = [
    ("all registers, 7 series", "xc7",
     "a1 <= a; d1 <= d; ad <= a1 + d1; b1 <= b; b2 <= b1; m <= ad * b2; p <= m + (f[2] ? 48'sd0 : p);"),
    ("no M register, 7 series", "xc7",
     "a1 <= a; d1 <= d; ad <= a1 + d1; b1 <= b; b2 <= b1; p <= ad * b2 + (f[1] ? 48'sd0 : p);"),
    ("no input registers, 7 series", "xc7", "m <= (a + d) * b; p <= m + (f[0] ? 48'sd0 : p);"),
    ("all registers, UltraScale+", "xcup",
     "a1 <= a; d1 <= d; ad <= a1 + d1; b1 <= b; b2 <= b1; m <= ad * b2; p <= m + (f[2] ? 48'sd0 : p);"),
]
MUL = """module top(input clk, input {s} [{wa}-1:0] a, input {s} [{wb}-1:0] b, output reg {s} [{wa}+{wb}-1:0] p);
  always @(posedge clk) p <= a * b;
endmodule
"""
SIZES = [("signed", 16, 16), ("signed", 18, 18), ("signed", 27, 18), ("unsigned", 18, 18), ("unsigned", 26, 17),
         ("signed", 28, 18), ("signed", 25, 25), ("signed", 32, 32)]


def netlist(src: str, family: str) -> str:
    exe = shutil.which("yosys") or shutil.which("yowasp-yosys")
    if not exe:
        sys.exit("packing.py needs Yosys: pip install yowasp-yosys")
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / "top.v").write_text(src)
        subprocess.run([exe, "-q", "-p", f"read_verilog top.v; synth_xilinx -family {family} -top top -noiopad; "
                        "write_verilog -noattr out.v"], cwd=d, check=True, capture_output=True)
        return (d / "out.v").read_text()


def count(net: str, pattern: str) -> int:
    return len(re.findall(rf"^  {pattern}\b", net, re.M))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sizes", action="store_true", help="only the slice count against operand width")
    args = ap.parse_args()
    if not args.sizes:
        regs = ("AREG", "DREG", "ADREG", "BREG", "MREG", "PREG")
        print(f"{'(a + d) * b, accumulated':30s} DSPs   FFs  LUTs  " + "  ".join(regs))
        for name, family, body in CASES:
            net = netlist(MAC.replace("BODY", body), family)
            line = f"{name:30s} {count(net, 'DSP48E[12]'):4d}  {count(net, 'FD[CPRS]E'):4d}  {count(net, 'LUT[1-6]'):4d}  "
            for reg in regs:
                m = re.search(rf"\.{reg}\((?:\d+'[dh])?(\d+)\)", net)
                line += f"{int(m.group(1)):>{len(reg)}d}  "
            print(line.rstrip())
        print()
    print("multiply            DSP48E2 slices")
    for sign, wa, wb in SIZES:
        net = netlist(MUL.format(s="signed" if sign == "signed" else "", wa=wa, wb=wb), "xcup")
        print(f"{sign:8s} {wa} x {wb}    {count(net, 'DSP48E2'):2d}")


if __name__ == "__main__":
    main()
