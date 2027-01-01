#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Which assertions does each open tool accept? Ask the tools: `make tools`.

Each line below is compiled on its own by Icarus Verilog, Verilator and Yosys. For Icarus, "yes"
also means that the simulation starts, because Icarus finds a missing system function only then.
"""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from prove import tools

HEAD = """module t;
  logic clk = 1'b0, rst = 1'b1, v = 1'b0, r = 1'b0, started = 1'b0;
  logic [3:0] d = 4'd0;
"""
CASES = [
    ("assert (x); in a clocked block", "always_ff @(posedge clk) if (!rst) assert (d < 15);"),
    ("assume (x); cover (x);", "always_ff @(posedge clk) begin assume (d < 15); cover (d == 3); end"),
    ("... else $error(\"...\")", "always @(posedge clk) assert (d < 15) else $error(\"d\");"),
    ("name: assert (x);", "always_ff @(posedge clk) begin d_ok: assert (d < 15); end"),
    ("$past(x), $stable(x)", "always_ff @(posedge clk) if (started) assert ($stable(d) || $past(r));"),
    ("assert property (@(posedge clk) ...)", "assert property (@(posedge clk) disable iff (rst) d < 15);"),
    ("... a |-> b, a |=> b", "assert property (@(posedge clk) disable iff (rst) v && !r |=> v);"),
    ("... a ##1 b", "assert property (@(posedge clk) disable iff (rst) v ##1 r |-> v);"),
    ("... s_eventually b", "assert property (@(posedge clk) v |-> s_eventually r);"),
    ("property ... endproperty", "property p; @(posedge clk) v |-> d < 15; endproperty\n  assert property (p);"),
]


def main() -> None:
    _, env = tools()
    yosys = env["YOSYS"]
    print(f"{'':<40}{'Icarus':>8}{'Verilator':>11}{'Yosys':>8}")
    with tempfile.TemporaryDirectory() as tmp:
        def ok(*cmd: str) -> bool:
            return subprocess.run(cmd, cwd=tmp, env=env, capture_output=True).returncode == 0

        for name, body in CASES:
            Path(tmp, "t.sv").write_text(f"{HEAD}  {body}\n  initial #1 $finish;\nendmodule\n")
            icarus = ok("iverilog", "-g2012", "-o", "t.vvp", "t.sv") and ok("vvp", "-n", "t.vvp")
            verilator = ok("verilator", "--lint-only", "--timing", "--assert", "-Wno-fatal", "t.sv")
            Path(tmp, "t.sv").write_text(f"{HEAD}  {body}\nendmodule\n")
            yosys_ok = ok(yosys, "-q", "-p", "read_verilog -sv -formal t.sv; prep -top t")
            print(f"{name:<40}" + "".join(f"{'yes' if x else 'no':>{w}}" for x, w in ((icarus, 8), (verilator, 11), (yosys_ok, 8))), flush=True)


if __name__ == "__main__":
    main()
