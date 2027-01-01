// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// One FIR, four ways to spend DSPs on it. Same taps, same sample rate, same clock.
// The structure is the transposed form, one multiplier per tap, all of them fed the same sample.
//   XW, CW     width of a sample and of a coefficient
//   SYMMETRIC  1: add the two samples that share a coefficient first, then multiply once
//
// Coefficients are parameters a tool cannot see through, so none turns into shifts and adds.

`default_nettype none

module fir_types #(
  parameter integer TAPS      = 16,
  parameter integer XW        = 16,
  parameter integer CW        = 16,
  parameter integer SYMMETRIC = 0
) (
  input  wire                     clk,
  input  wire signed [XW-1:0]     x,
  input  wire [TAPS*CW-1:0]       h,        // tap 0 in the low bits
  output wire signed [XW+CW+4:0]  y
);
  localparam integer M  = SYMMETRIC ? TAPS / 2 : TAPS;
  localparam integer PW = XW + CW + 1;
  localparam integer SW = XW + CW + 5;

  reg signed [XW-1:0] d [0:TAPS-1];
  integer n;
  always @(posedge clk) begin
    d[0] <= x;
    for (n = 1; n < TAPS; n = n + 1)
      d[n] <= d[n-1];
  end

  wire signed [SW-1:0] chain [0:M];
  assign chain[0] = {SW{1'b0}};
  assign y = chain[M];

  genvar k;
  generate
    for (k = 0; k < M; k = k + 1) begin : g_tap
      wire signed [CW-1:0] hk = h[k*CW +: CW];
      reg  signed [CW-1:0] h1;
      reg  signed [XW:0]   s;
      reg  signed [PW-1:0] m;
      reg  signed [SW-1:0] acc;
      always @(posedge clk) begin
        h1  <= hk;
        s   <= SYMMETRIC ? d[k] + d[TAPS-1-k] : {d[k][XW-1], d[k]};
        m   <= s * h1;
        acc <= chain[k] + m;
      end
      assign chain[k+1] = acc;
    end
  endgenerate
endmodule

`default_nettype wire
