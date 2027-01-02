// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Stand-ins for two AMD primitives, so open simulators can run the board top level.
// Simulation only. Vivado uses its own.
/* verilator lint_off DECLFILENAME */
`timescale 1ns / 1ps

module IBUFDS (
    input  logic I,
    input  logic IB,
    output logic O
);
  // Like the real buffer: I and IB must disagree. If they do not, the output is unknown.
  assign O = (I ^ IB) === 1'b1 ? I : 1'bx;
endmodule

module BUFG (
    input  logic I,
    output logic O
);
  assign O = I;
endmodule
