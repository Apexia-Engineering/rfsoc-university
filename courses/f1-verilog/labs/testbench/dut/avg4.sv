// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// avg4: the average of every four samples. Given, and correct.
//
// The specification:
//   1. A sample is accepted at a rising edge with in_valid high. With in_valid low, x is ignored
//      and nothing changes.
//   2. After every fourth accepted sample, y shows the average of those four, and out_valid is
//      high for exactly one clock: the clock after the edge that accepted the fourth.
//   3. The average is rounded to the nearest whole number. Halves round up: 2.5 gives 3 and
//      -2.5 gives -2.
//   4. No input can make it overflow: four samples of 2047 average to 2047, and four of -2048
//      to -2048.
//   5. rst is synchronous. It forgets any samples of an unfinished group and drives out_valid low.

module avg4 (
    input  logic               clk,
    input  logic               rst,
    input  logic               in_valid,
    input  logic signed [11:0] x,
    output logic               out_valid,
    output logic signed [11:0] y
);

  logic signed [13:0] acc;    // the sum so far: up to four 12-bit samples need 14 bits
  logic signed [13:0] total;
  logic [1:0]         count;  // samples accepted in this group

  assign total = acc + 14'(x);

  always_ff @(posedge clk) begin
    out_valid <= 1'b0;
    if (rst) begin
      acc   <= '0;
      count <= '0;
    end else if (in_valid) begin
      count <= count + 2'd1;
      if (count == 2'd3) begin
        y         <= 12'((total + 14'sd2) >>> 2);
        out_valid <= 1'b1;
        acc       <= '0;
      end else begin
        acc <= total;
      end
    end
  end

endmodule
