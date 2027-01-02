// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// One signed multiplier with registers around it: the smallest question about DSP cost.

`default_nettype none

module mult #(
  parameter integer A = 16,
  parameter integer B = 16
) (
  input  wire                  clk,
  input  wire signed [A-1:0]   a,
  input  wire signed [B-1:0]   b,
  output reg  signed [A+B-1:0] p
);
  reg signed [A-1:0]   a1;
  reg signed [B-1:0]   b1;
  reg signed [A+B-1:0] m;
  always @(posedge clk) begin
    a1 <= a;
    b1 <= b;
    m  <= a1 * b1;
    p  <= m;
  end
endmodule

`default_nettype wire
