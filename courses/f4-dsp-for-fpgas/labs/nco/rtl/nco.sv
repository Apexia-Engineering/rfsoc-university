// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// nco: a 32-bit phase accumulator and a quarter-wave sine table, read twice for cos
// and sin. Three clocks from accumulator to output. RFSoC University, F4 module 5.
//
// The table holds only the first quarter of a sine, 256 steps. Write the folding:
//   1. addr_s and addr_c: in quadrants 1 and 3 (the second-highest phase bit is 1)
//      the table runs backwards.
//   2. neg_s and neg_c: in quadrants 2 and 3 (the highest phase bit is 1) the
//      output is negative.
// Right now both are ignored, so the output is four copies of the first quarter.
module nco (
    input  logic               clk,
    input  logic               rst,
    input  logic [31:0]        ftw,     // output frequency = ftw * fclk / 2**32
    output logic signed [15:0] cos,
    output logic signed [15:0] sin
);
  logic [31:0] acc;
  logic [9:0] phase_s, phase_c;         // the top 10 bits; the other 22 are the truncation
  logic [7:0] addr_s, addr_c;
  logic [14:0] mag_s, mag_c;
  logic [1:0] neg_s, neg_c;             // sign, delayed to meet the table's output

  assign phase_s = acc[31:22];
  assign phase_c = acc[31:22] + 10'd256;  // a cosine is a sine a quarter turn ahead

  always_ff @(posedge clk) begin
    acc <= rst ? '0 : acc + ftw;

    addr_s <= phase_s[7:0];             // your folding
    addr_c <= phase_c[7:0];

    // Quadrants 2 and 3 are the negative half.
    neg_s  <= {neg_s[0], 1'b0};
    neg_c  <= {neg_c[0], 1'b0};

    sin <= neg_s[1] ? -$signed({1'b0, mag_s}) : $signed({1'b0, mag_s});
    cos <= neg_c[1] ? -$signed({1'b0, mag_c}) : $signed({1'b0, mag_c});
  end

  quarter_sine table_s (.clk(clk), .addr(addr_s), .data(mag_s));
  quarter_sine table_c (.clk(clk), .addr(addr_c), .data(mag_c));
endmodule
