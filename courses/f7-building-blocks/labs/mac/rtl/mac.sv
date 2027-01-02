// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// mac: multiply and accumulate, written so that all of it fits inside one DSP48E2.
// RFSoC University, F7 module 5.
//
// Your turn. The arithmetic is right and the control is not: first and last arrive with a and b,
// but the product they belong to reaches the accumulator two clocks later. Delay the control
// signals so that each one meets its own product.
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

  always_ff @(posedge clk) begin
    a1 <= a;
    b1 <= b;
    m2 <= a1 * b1;

    // your turn: these use the control signals of the wrong clock
    out_valid <= in_valid && last;
    if (in_valid) acc3 <= (first ? 48'sd0 : acc3) + 48'(m2);  // one adder: first only hides the old sum
  end

  assign p = acc3;

endmodule
