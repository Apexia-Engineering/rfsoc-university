// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A stand-in for AMD's ILA with the same ports. The testbench samples the probes itself.
module ila_worker (
    input logic        clk,
    input logic [0:0]  probe0,
    input logic [9:0]  probe1,
    input logic [31:0] probe2,
    input logic [0:0]  probe3,
    input logic [9:0]  probe4
);
endmodule
