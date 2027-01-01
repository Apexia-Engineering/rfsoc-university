#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What it costs to turn a memory into registers, as ARRAY_PARTITION type=complete does.

    pip install yowasp-yosys
    python3 partition_cost.py                 depths 16 to 256, 16 bits wide (some minutes)
    python3 partition_cost.py 16 64           only these depths
    python3 partition_cost.py --save          also write partition_cost.json, for the figure

One array, one write and one read for each clock, at addresses that change. Yosys builds it
for UltraScale+ twice: once as it likes, and once with every kind of memory forbidden, which
leaves registers and multiplexers. The register counts are exact in any tool. The LUT counts
are Yosys's: Vivado will print others, of the same order.
"""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
WIDTH = 16
VERILOG = """
module mem #(parameter D = 256, parameter A = 8, parameter W = 16) (
    input clk, input we, input [A-1:0] wa, input [W-1:0] wd, input [A-1:0] ra, output reg [W-1:0] rd);
  reg [W-1:0] m [0:D-1];
  always @(posedge clk) begin
    if (we) m[wa] <= wd;
    rd <= m[ra];
  end
endmodule
"""


def build(depth: int, registers: bool) -> dict[str, int]:
    exe = shutil.which("yosys") or shutil.which("yowasp-yosys")
    if not exe:
        sys.exit("partition_cost.py needs Yosys: pip install yowasp-yosys")
    how = "-nobram -nolutram" if registers else ""
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "mem.v").write_text(VERILOG)
        script = (f"read_verilog mem.v; chparam -set D {depth} -set A {math.ceil(math.log2(depth))} -set W {WIDTH} mem; "
                  f"synth_xilinx -family xcup -flatten -noiopad -top mem {how}; tee -o stat.txt stat")
        subprocess.run([exe, "-q", "-p", script], cwd=tmp, check=True, capture_output=True)
        cells = {name: int(n) for n, name in re.findall(r"^\s+(\d+)\s+(\w+)\s*$", (Path(tmp) / "stat.txt").read_text(), re.M)}
    # A RAM64M8 is the eight LUTs of a slice used as memory; RAM32M16 likewise.
    lutram = 8 * sum(n for c, n in cells.items() if re.match(r"RAM(64M8|32M16)", c))
    return {"ff": sum(n for c, n in cells.items() if c.startswith("FD")),
            "lut": sum(n for c, n in cells.items() if re.fullmatch(r"LUT\d", c)) + lutram,
            "bram18": sum(n for c, n in cells.items() if c.startswith("RAMB18")) + 2 * sum(n for c, n in cells.items() if c.startswith("RAMB36"))}


def main() -> None:
    depths = [int(a) for a in sys.argv[1:] if a.isdigit()] or [16, 32, 64, 128, 256]
    rows = []
    print(f"{WIDTH} bits wide   as a memory               as registers")
    print("depth        LUTs   FFs  BRAM18          LUTs    FFs")
    for d in depths:
        m, r = build(d, False), build(d, True)
        rows.append({"depth": d, "memory": m, "registers": r})
        print(f"{d:>5}       {m['lut']:>5} {m['ff']:>5} {m['bram18']:>7}         {r['lut']:>5}  {r['ff']:>5}", flush=True)
    if "--save" in sys.argv[1:]:
        (HERE / "partition_cost.json").write_text(json.dumps({"width": WIDTH, "rows": rows}, indent=1) + "\n")


if __name__ == "__main__":
    main()
