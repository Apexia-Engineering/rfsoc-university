// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// mac: multiply and accumulate, written so that all of it fits inside one DSP48E2.
// RFSoC University, F7 module 5 (reference answer).
//
//   Each valid clock brings one pair a, b. first marks the first pair of a sum, last the final one.
//   Three clocks after last, out_valid is high for one clock and p is the sum of a * b.
//   Pipeline: a1, b1 (the DSP's input registers), m2 (its multiplier register), acc3 (its output).

module mac #(
    parameter int A_W = 27,  // at most 27
    parameter int B_W = 18   // at most 18
) (
    input  logic               clk,
    input  logic               in_valid,
    input  logic               first,
    input  logic               last,
    input  logic signed [A_W-1:0] a,
    input  logic signed [B_W-1:0] b,
    output logic               out_valid,
    output logic signed [47:0] p
);

  logic signed [A_W-1:0]     a1;
  logic signed [B_W-1:0]     b1;
  logic signed [A_W+B_W-1:0] m2;
  logic signed [47:0]        acc3 = '0;

  logic valid1 = 1'b0, valid2 = 1'b0;
  logic first1, first2, last1, last2;

  always_ff @(posedge clk) begin
    a1 <= a;
    b1 <= b;
    m2 <= a1 * b1;

    // the control signals travel beside the data, one register per stage
    {valid1, first1, last1} <= {in_valid, first, last};
    {valid2, first2, last2} <= {valid1, first1, last1};

    out_valid <= valid2 && last2;
    if (valid2) acc3 <= (first2 ? 48'sd0 : acc3) + 48'(m2);  // one adder: first only hides the old sum
  end

  assign p = acc3;

endmodule
