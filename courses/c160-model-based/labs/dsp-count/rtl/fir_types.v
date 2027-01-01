// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// One FIR, several ways to spend DSPs on it. Same taps, same sample rate, same clock.
// Systolic form: each tap multiplies, adds the sum from the tap before it, and registers.
// The samples move two registers per tap, so they stay in step with the sum.
//   XW, CW     width of a sample and of a coefficient
//   SYMMETRIC  1: the two samples that share a coefficient are added first and multiplied once
//
// The coefficients are inputs, so the synthesis tool cannot turn any of them into shifts and adds.

`default_nettype none

module fir_types #(
  parameter integer TAPS      = 16,       // even
  parameter integer XW        = 16,
  parameter integer CW        = 16,
  parameter integer SYMMETRIC = 0
) (
  input  wire                     clk,
  input  wire signed [XW-1:0]     x,
  input  wire [TAPS*CW-1:0]       h,      // tap 0 in the low bits
  output wire signed [XW+CW+4:0]  y
);
  localparam integer M   = (SYMMETRIC != 0) ? TAPS / 2 : TAPS;      // multipliers
  localparam integer LEN = (SYMMETRIC != 0) ? TAPS : 2 * TAPS - 1;  // delay line
  localparam integer SW  = XW + CW + 5;                             // 1 bit for the pair, 4 to add 16

  reg signed [XW-1:0] d [0:LEN-1];
  integer n;
  always @(posedge clk) begin
    d[0] <= x;
    for (n = 1; n < LEN; n = n + 1)
      d[n] <= d[n-1];
  end

  wire signed [SW-1:0] chain [0:M];
  assign chain[0] = {SW{1'b0}};
  assign y = chain[M];

  genvar k;
  generate
    for (k = 0; k < M; k = k + 1) begin : g_tap
      wire signed [XW-1:0] partner = (SYMMETRIC != 0) ? d[TAPS-1] : {XW{1'b0}};
      reg  signed [CW-1:0] h1;
      reg  signed [XW:0]   s;
      reg  signed [SW-1:0] m;
      reg  signed [SW-1:0] acc;
      always @(posedge clk) begin
        h1  <= h[k*CW +: CW];
        s   <= d[2*k] + partner;
        m   <= s * h1;
        acc <= chain[k] + m;
      end
      assign chain[k+1] = acc;
    end
  endgenerate

  generate
    if (SYMMETRIC != 0) begin : g_unused      // the other half of h is the same numbers again
      wire unused = ^h[TAPS*CW-1:M*CW];
    end
  endgenerate
endmodule

`default_nettype wire
