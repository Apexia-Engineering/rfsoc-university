#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What synthesis keeps of led_ctrl when it is wired up, and when something is missing. Needs Yosys.

    make registers
"""
from pathlib import Path

import c120lab

LAB = Path(__file__).resolve().parent

# The same core in four surroundings. `ctrl` is what the processor would drive.
CASES = {
    "wired up": "input [31:0] ctrl, output [31:0] status, output [3:0] led",
    "status left open": "input [31:0] ctrl, output [3:0] led",
    "LED pins left open": "input [31:0] ctrl, output [31:0] status",
    "ctrl tied to 0, status left open": "output [3:0] led",
}


def main() -> None:
    core = c120lab.source(LAB, "led_ctrl")
    work = LAB / "build" / "registers"
    print(f"{'':34} registers  LUTs")
    for i, (name, ports) in enumerate(CASES.items()):
        w = work / str(i)
        w.mkdir(parents=True, exist_ok=True)
        conn = ", ".join(f".{p}({p if p in ports else v})" for p, v in
                         (("ctrl", "32'd0"), ("status", ""), ("led", "")))
        (w / "around.sv").write_text(
            f"module around (input clk, input resetn, input [3:0] sw, input [3:0] pb, {ports});\n"
            f"  led_ctrl core (.clk(clk), .resetn(resetn), .sw(sw), .pb(pb), {conn});\nendmodule\n")
        c = c120lab.cells([core, w / "around.sv"], "around", w, top_vhdl="led_ctrl")
        print(f"{name:34} {c['registers']:9}  {c['luts']:4}")


if __name__ == "__main__":
    main()
