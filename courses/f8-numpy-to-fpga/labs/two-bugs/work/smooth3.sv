// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// smooth3: y[n] = floor((x[n] + 2 x[n-1] + x[n-2]) / 4), signed 8-bit samples.
// Valid/ready on both sides, one clock of latency, one sample per clock.
// RFSoC University, F8 module 4.
//
// Your turn. This filter compiles, lints clean and has two bugs in it. One is a
// math bug and one is a streaming bug. Do not hunt through the code yet: run
// `make test`, look at the eight numbers, and decide from them what is wrong.
`default_nettype none

module smooth3 (
  input  wire               clk,
  input  wire               rst,      // synchronous, active high
  input  wire               s_valid,
  output wire               s_ready,
  input  wire  signed [7:0] s_data,
  output logic              m_valid,
  input  wire               m_ready,
  output logic signed [7:0] m_data
);

  logic signed [7:0] d1, d2;          // the previous sample and the one before

  // Widen first, then do arithmetic: the sum lies between -512 and +508,
  // which needs exactly 10 signed bits.
  wire signed [9:0] x0  = 10'(s_data);
  wire signed [9:0] x1  = 10'(d1);
  wire signed [9:0] x2  = 10'(d2);
  wire signed [9:0] sum = x0 + (x1 <<< 1) + x2;
  wire signed [7:0] y   = 8'(sum / 10'sd4);

  assign s_ready = m_ready || !m_valid;

  always_ff @(posedge clk) begin
    if (rst) begin
      d1      <= 0;
      d2      <= 0;
      m_valid <= 1'b0;
      m_data  <= 0;
    end else begin
      if (s_ready) begin
        d1      <= s_data;
        d2      <= d1;
        m_data  <= y;
        m_valid <= s_valid;
      end
    end
  end

endmodule

`default_nettype wire
