// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// lint_me: a 4-bit adder with a bug that simulates without complaint.
// S1 module 5 has you find it with Verilator's linter.

`timescale 1ns / 1ps

module lint_me (
    input  wire [3:0] a,
    input  wire [3:0] b,
    output wire [3:0] sum   // one bit too narrow: 15 + 1 gives 0
);

  wire [4:0] total = a + b;  // the full 5-bit result
  assign sum = total;        // drops the carry, silently, in every simulator

endmodule
