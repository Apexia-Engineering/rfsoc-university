#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Which SystemVerilog features do your tools accept?

    python3 support.py            try every feature on Icarus, Verilator and Yosys
    python3 support.py struct     only the features whose name contains "struct"

Each feature is one small module. Design features are compiled by Icarus, linted by Verilator and
read by Yosys. Testbench features are also run, and must print OK. "yes" means the tool accepted
it. It does not prove that every use of the feature works.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB.parent))
import f1map  # noqa: E402

PKG = "package p; typedef logic [7:0] byte_t; typedef enum logic [1:0] {A, B, C} s_t; typedef struct packed {logic last; byte_t data;} beat_t; endpackage\n"
STRUCT = "typedef struct packed {logic last; logic [7:0] data;} beat_t;"
PORTS = "(input logic clk, input logic [7:0] d, output logic [7:0] q)"

DESIGN = {
    "package, used as p::name": PKG + "module t (input logic clk, input p::byte_t d, output p::byte_t q); always_ff @(posedge clk) q <= d; endmodule",
    "package, import in the module header": PKG + "module t import p::*; (input logic clk, input byte_t d, output byte_t q); always_ff @(posedge clk) q <= d; endmodule",
    "enum": "module t (input logic clk, rst, output logic busy); typedef enum logic [1:0] {IDLE, RUN, DONE} s_t; s_t s; always_ff @(posedge clk) if (rst) s <= IDLE; else case (s) IDLE: s <= RUN; RUN: s <= DONE; default: s <= IDLE; endcase assign busy = s != IDLE; endmodule",
    "packed struct": f"module t {PORTS}; {STRUCT} beat_t b; always_ff @(posedge clk) begin b.data <= d; b.last <= 1'b0; end assign q = b.data ^ {{7'd0, b.last}}; endmodule",
    "packed struct from a package as a port": PKG + "module t (input logic clk, input p::beat_t d, output p::beat_t q); always_ff @(posedge clk) q <= d; endmodule",
    "struct pattern '{last: 1, data: d}": f"module t {PORTS}; {STRUCT} beat_t b; always_ff @(posedge clk) b <= '{{last: 1'b1, data: d}}; assign q = b.data ^ {{7'd0, b.last}}; endmodule",
    "memory of structs, read as mem[i].data": f"module t (input logic clk, input logic [1:0] a, input logic [8:0] d, output logic [7:0] q, output logic l); {STRUCT} beat_t mem [0:3]; always_ff @(posedge clk) mem[a] <= d; assign q = mem[a].data; assign l = mem[a].last; endmodule",
    "unpacked struct": f"module t {PORTS}; typedef struct {{logic last; logic [7:0] data;}} beat_t; beat_t b; always_ff @(posedge clk) begin b.data <= d; b.last <= 1'b0; end assign q = b.data; endmodule",
    "interface with modports as a port": "interface s_if (input logic clk); logic [7:0] data; modport source(output data, input clk); modport sink(input data, input clk); endinterface\nmodule src (s_if.source m, input logic [7:0] d); always_ff @(posedge m.clk) m.data <= d; endmodule\nmodule snk (s_if.sink s, output logic [7:0] q); assign q = s.data; endmodule\n" + f"module t {PORTS}; s_if s (.clk(clk)); src u0 (.m(s), .d(d)); snk u1 (.s(s), .q(q)); endmodule",
    "type as a parameter": "module r #(parameter type T = logic) (input logic clk, input T d, output T q); always_ff @(posedge clk) q <= d; endmodule\n" + f"module t {PORTS}; r #(.T(logic [7:0])) u (.clk(clk), .d(d), .q(q)); endmodule",
    "unpacked array as a port": "module s (input logic [7:0] a [0:1], output logic [7:0] y); assign y = a[0] ^ a[1]; endmodule\nmodule t (input logic [7:0] x, y, output logic [7:0] q); logic [7:0] a [0:1]; assign a[0] = x; assign a[1] = y; s u (.a(a), .y(q)); endmodule",
    "function with return": "module t (input logic [3:0] a, output logic [3:0] y); function automatic logic [3:0] g(input logic [3:0] b); return b ^ (b >> 1); endfunction assign y = g(a); endmodule",
    "function that assigns its own name": "module t (input logic [3:0] a, output logic [3:0] y); function automatic logic [3:0] g(input logic [3:0] b); g = b ^ (b >> 1); endfunction assign y = g(a); endmodule",
    "inside {[0:9]}": "module t (input logic [7:0] a, output logic y); assign y = a inside {[8'd0:8'd9]}; endmodule",
    "bit reversal with {<<{a}}": "module t (input logic [7:0] a, output logic [7:0] y); assign y = {<<{a}}; endmodule",
    "size cast 5'(a), fill '0, .clk shorthand": "module r (input logic clk, input logic [4:0] d, output logic [4:0] q); always_ff @(posedge clk) q <= d; endmodule\nmodule t (input logic clk, input logic [7:0] a, output logic [4:0] q); logic [4:0] d; assign d = (a == '0) ? '1 : 5'(a); r u (.clk, .d, .q); endmodule",
    "assert property": "module t (input logic clk, v, r); a1: assert property (@(posedge clk) v && !r |=> v); endmodule",
}
BENCH = {
    "enum .name()": 'module t; typedef enum logic [1:0] {IDLE, RUN} s_t; s_t s; initial begin s = RUN; if (s.name() == "RUN") $display("OK"); $finish; end endmodule',
    "queue": 'module t; int q[$]; initial begin q.push_back(3); q.push_back(4); if (q.pop_front() == 3 && q.size() == 1) $display("OK"); $finish; end endmodule',
    "class": 'module t; class C; int x; function new(int a); x = a; endfunction endclass C c; initial begin c = new(5); if (c.x == 5) $display("OK"); $finish; end endmodule',
    "covergroup": 'module t; logic [1:0] s; covergroup cg; coverpoint s; endgroup cg c; initial begin c = new; s = 1; c.sample(); $display("OK"); $finish; end endmodule',
}


def ok(cmd: list[str], cwd: str, want: str = "") -> bool:
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return r.returncode == 0 and want in r.stdout


def try_it(code: str, bench: bool) -> tuple[bool, bool, bool | None]:
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "t.sv").write_text(code + "\n")
        icarus = ok(["iverilog", "-g2012", "-s", "t", "-o", "t.vvp", "t.sv"], tmp)
        if bench:
            icarus = icarus and ok(["vvp", "-n", "t.vvp"], tmp, "OK")
            verilator = ok(["verilator", "--binary", "-Wno-fatal", "-CFLAGS", "-O0", "--top-module", "t", "-o", "sim", "t.sv"], tmp) and ok(["obj_dir/sim"], tmp, "OK")
            return icarus, verilator, None
        verilator = ok(["verilator", "--lint-only", "--timing", "--assert", "-Wno-fatal", "--top-module", "t", "t.sv"], tmp)
        tool = f1map.find_yosys()
        yosys = ok([tool, "-q", "-p", "read_verilog -sv t.sv; hierarchy -check -top t; proc"], tmp) if tool else None
        return icarus, verilator, yosys


def main() -> int:
    only = sys.argv[1] if len(sys.argv) > 1 else ""
    say = {True: "yes", False: "NO", None: "-"}
    print(f"{'':<42} {'Icarus':<8} {'Verilator':<10} Yosys")
    for group, bench in ((DESIGN, False), (BENCH, True)):
        for name, code in group.items():
            if only in name:
                i, v, y = try_it(code, bench)
                print(f"{name:<42} {say[i]:<8} {say[v]:<10} {say[y]}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
