// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// level_trigger: high when any of the LANES complex samples of a clock is stronger than a level.
// RFSoC University, 120 module 13 (your turn: this version is right, and too slow).
//
//   size of a sample   |I| + |Q|, 17 bits: no multiplier, and within 3 dB of the true magnitude
//   out_trig           largest size in the clock > level
//   out_valid          in_valid, delayed as much as out_trig is
//
// Everything happens between one input register and one output register. Keep the
// behaviour and the ports, and cut the path. Any latency is fine as long as
// out_valid has the same.

`default_nettype none

module level_trigger #(
  parameter integer LANES = 8            // a power of two
) (
  input  wire                aclk,
  input  wire [32*LANES-1:0] in_data,    // {Q, I} per sample, the oldest in the low bits
  input  wire                in_valid,
  input  wire [16:0]         level,      // steady: it changes only while nobody listens
  output reg                 out_valid,
  output reg                 out_trig
);

  reg [32*LANES-1:0] data;
  reg                valid;

  function [15:0] size16(input [15:0] x);          // |x|. -32768 gives 32768, which fits unsigned
    size16 = x[15] ? (~x + 16'd1) : x;
  endfunction

  integer    n;
  reg [16:0] size, largest;

  always @(*) begin
    largest = 17'd0;
    size    = 17'd0;
    for (n = 0; n < LANES; n = n + 1) begin
      size = {1'b0, size16(data[32*n +: 16])} + {1'b0, size16(data[32*n+16 +: 16])};
      if (size > largest) largest = size;
    end
  end

  always @(posedge aclk) begin
    data      <= in_data;
    valid     <= in_valid;
    out_trig  <= valid & (largest > level);
    out_valid <= valid;
  end

endmodule

`default_nettype wire
