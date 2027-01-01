// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// level_trigger: high when any of the LANES complex samples of a clock is stronger than a level.
// RFSoC University, 120 module 13 (reference answer).
//
//   size of a sample   |I| + |Q|, 17 bits: no multiplier, and within 3 dB of the true magnitude
//   out_trig           any size in the clock > level
//   out_valid          in_valid, delayed as much as out_trig is
//
// The largest of eight sizes is above the level exactly when one of the eight is, so
// the chain of comparisons was never needed: every lane compares for itself, and the
// eight answers are ORed. What is left is cut into one small step per clock:
//
//   1 register    2 magnitudes    3 sum    4 compare    5 OR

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
  reg [16*LANES-1:0] mag_i, mag_q;
  reg [17*LANES-1:0] size;
  reg [LANES-1:0]    above;
  reg [16:0]         level_q;            // a copy next to the comparators
  reg [3:0]          valid;

  function [15:0] size16(input [15:0] x);          // |x|. -32768 gives 32768, which fits unsigned
    size16 = x[15] ? (~x + 16'd1) : x;
  endfunction

  integer n;

  always @(posedge aclk) begin
    data    <= in_data;
    level_q <= level;
    for (n = 0; n < LANES; n = n + 1) begin
      mag_i[16*n +: 16] <= size16(data[32*n +: 16]);
      mag_q[16*n +: 16] <= size16(data[32*n+16 +: 16]);
      size[17*n +: 17]  <= {1'b0, mag_i[16*n +: 16]} + {1'b0, mag_q[16*n +: 16]};
      above[n]          <= size[17*n +: 17] > level_q;
    end
    valid     <= {valid[2:0], in_valid};
    out_valid <= valid[3];
    out_trig  <= valid[3] & (|above);
  end

endmodule

`default_nettype wire
