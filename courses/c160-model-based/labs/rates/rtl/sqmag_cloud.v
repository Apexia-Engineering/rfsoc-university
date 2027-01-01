// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// |I + jQ|^2 as one block of logic with no register inside. DELAY_PS is how long an input
// change takes to reach the slowest output bits; the others are a third faster, because no two
// bits of real logic take the same time. Zero is what an ordinary RTL simulation assumes.

`timescale 1ps/1ps
`default_nettype none

module sqmag_cloud #(
  parameter integer DELAY_PS = 0
) (
  input  wire signed [15:0] i,
  input  wire signed [15:0] q,
  output reg         [31:0] p
);
  wire [31:0] sum = i * i + q * q;
  // Delayed this way, every input change travels through: a new one does not cancel the last.
  always @(sum) begin
    p[15:0]  <= #(2 * DELAY_PS / 3) sum[15:0];
    p[31:16] <= #(DELAY_PS) sum[31:16];
  end
endmodule

`default_nettype wire
