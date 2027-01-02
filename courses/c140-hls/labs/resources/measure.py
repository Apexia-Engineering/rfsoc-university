#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Ask Yosys what multipliers, memories and a multiply-accumulate cost on UltraScale+.

    pip install yowasp-yosys
    python3 measure.py            print the tables (a few minutes)
    python3 measure.py --save     also write measured.json, which the tests read

Yosys is not Vivado, and neither is Vitis HLS. What carries over is the arithmetic: how wide a
DSP slice is and what shapes a block RAM has are facts of the chip.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
F4 = HERE.parents[2] / "f4-dsp-for-fpgas" / "labs" / "dsp48" / "solution" / "dsp48_mac.sv"
PRODUCTS = [(16, 16), (18, 18), (27, 18), (19, 19), (28, 18), (25, 25), (32, 32), (35, 27)]
ARRAYS = [(1024, 16), (1024, 32), (2048, 18), (4096, 16), (4096, 32), (4096, 64), (512, 36), (16384, 16)]


def mac(inputs: int, total: int) -> str:
    """(a + d) * b, summed in 48 bits, with `total` bits for a + d, in the registers of F4's design."""
    return f"""
module mac_{inputs}_{total}(input clk, input signed [{inputs - 1}:0] a, d, input signed [17:0] b, input first, output reg signed [47:0] p);
  reg signed [{inputs - 1}:0] a1, d1; reg signed [{total - 1}:0] ad; reg signed [17:0] b1, b2; reg signed [{total + 17}:0] m; reg [2:0] f;
  always @(posedge clk) begin
    a1 <= a; d1 <= d; ad <= a1 + d1; b1 <= b; b2 <= b1; m <= ad * b2; f <= {{f[1:0], first}};
    p <= f[2] ? m : p + m;
  end
endmodule
"""


def source() -> dict[str, str]:
    tops = {}
    for a, b in PRODUCTS:
        tops[f"mul_{a}_{b}"] = (f"module mul_{a}_{b}(input clk, input signed [{a - 1}:0] a, input signed [{b - 1}:0] b, output reg signed [{a + b - 1}:0] p);\n"
                                f"  reg signed [{a - 1}:0] x; reg signed [{b - 1}:0] y; reg signed [{a + b - 1}:0] m;\n"
                                "  always @(posedge clk) begin x <= a; y <= b; m <= x * y; p <= m; end\nendmodule\n")
    for w, b in ARRAYS:
        n = (w - 1).bit_length()
        tops[f"ram_{w}_{b}"] = (f"module ram_{w}_{b}(input clk, input we, input [{n - 1}:0] wa, ra, input [{b - 1}:0] d, output reg [{b - 1}:0] q);\n"
                                f"  reg [{b - 1}:0] m [0:{w - 1}];\n  always @(posedge clk) begin if (we) m[wa] <= d; q <= m[ra]; end\nendmodule\n")
    for i, t in ((26, 27), (27, 28)):
        tops[f"mac_{i}_{t}"] = mac(i, t)
    return tops


def main() -> None:
    exe = shutil.which("yosys") or shutil.which("yowasp-yosys")
    if not exe:
        sys.exit("measure.py needs Yosys: pip install yowasp-yosys")
    tops = source()
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / "f4.sv").write_text(F4.read_text())
        script = f"read_verilog -sv f4.sv; synth_xilinx -family xcup -flatten -noiopad -top dsp48_mac; tee -o dsp48_mac.txt stat; design -reset; "
        for top, text in tops.items():
            (d / f"{top}.v").write_text(text)
            script += f"read_verilog {top}.v; synth_xilinx -family xcup -flatten -noiopad -top {top}; tee -o {top}.txt stat; design -reset; "
        subprocess.run([exe, "-q", "-p", script], cwd=d, check=True, capture_output=True)

        def cells(top: str) -> dict[str, int]:
            found = {c: int(n) for n, c in re.findall(r"^\s+(\d+)\s+(\w+)\s*$", (d / f"{top}.txt").read_text(), re.M)}
            pick = lambda pattern: sum(n for c, n in found.items() if re.match(pattern, c))  # noqa: E731
            return {"dsp": pick("DSP48E2"), "bram18": pick("RAMB18") + 2 * pick("RAMB36"), "lut": pick(r"LUT\d"), "ff": pick("FD"), "carry8": pick("CARRY")}

        out = {"products": [[a, b, cells(f"mul_{a}_{b}")["dsp"]] for a, b in PRODUCTS],
               "arrays": [[w, b, cells(f"ram_{w}_{b}")["bram18"]] for w, b in ARRAYS],
               "mac": {"F4's dsp48_mac": cells("dsp48_mac"), "a and d of 26 bits": cells("mac_26_27"), "a and d of 27 bits, sum of 28": cells("mac_27_28")}}
    print("signed product   DSP slices")
    for a, b, n in out["products"]:
        print(f"{a:>6} x {b:<2}       {n:>2}")
    print("\nwords x bits     BRAM18")
    for w, b, n in out["arrays"]:
        print(f"{w:>6} x {b:<2}       {n:>2}")
    print("\n(a + d) * b, summed              DSP   FFs  LUTs  CARRY8")
    for name, c in out["mac"].items():
        print(f"{name:<32} {c['dsp']:>3} {c['ff']:>5} {c['lut']:>5} {c['carry8']:>7}")
    if "--save" in sys.argv[1:]:
        (HERE / "measured.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
