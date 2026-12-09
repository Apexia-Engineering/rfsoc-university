// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// counter: free-running up counter with synchronous reset and enable.
// RFSoC University, S1 smoke test. The VHDL twin is counter.vhd.

`timescale 1ns / 1ps
`default_nettype none

module counter #(
    parameter integer WIDTH = 8
) (
    input  wire             clk,
    input  wire             rst,    // synchronous, active high
    input  wire             en,     // count when high
    output reg  [WIDTH-1:0] count
);

  always @(posedge clk) begin
    if (rst) begin
      count <= {WIDTH{1'b0}};
    end else if (en) begin
      count <= count + 1'b1;  // wraps from all ones to zero
    end
  end

endmodule

`default_nettype wire
