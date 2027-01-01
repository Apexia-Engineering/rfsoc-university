// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// x * x for a 24-bit signed x, in two DSP slices. Latency 4 clocks.
//
// A DSP slice multiplies 27 x 18 bits, so a 24-bit square takes two of them:
//   x = high * 2^17 + low   ->   x * x = (x * high) * 2^17 + x * low
// The second product runs one clock behind the first, and the sum that joins
// them is the 17-bit shift the DSP cascade has built in.

`default_nettype none

module square24 (
  input  wire logic               clk,
  input  wire logic signed [23:0] x,
  output logic [47:0]             y
);

  logic signed [23:0] x1, x2;
  logic signed [41:0] m_low, p_low;
  logic signed [30:0] m_high, p_high;
  logic [16:0]        low4;

  always_ff @(posedge clk) begin
    x1     <= x;
    m_low  <= x1 * $signed({1'b0, x1[16:0]});
    x2     <= x1;
    p_low  <= m_low;
    m_high <= x2 * $signed(x2[23:17]);
    p_high <= m_high + 31'(p_low >>> 17);
    low4   <= p_low[16:0];
  end
  assign y = {p_high, low4};

endmodule

`default_nettype wire
