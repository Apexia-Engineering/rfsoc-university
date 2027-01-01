// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// latch_vs_ff: an accidental latch beside the flip-flop that was probably meant.
// For the timing puzzle in F1 module 3. Do not copy the first block into a design.

module latch_vs_ff (
    input  logic clk,
    input  logic en,
    input  logic d,
    output logic y_latch,
    output logic y_ff
);

  always_latch begin
    if (en) y_latch = d;  // with always_comb this is the same latch, and a bug
  end

  always_ff @(posedge clk) begin
    if (en) y_ff <= d;
  end

endmodule
