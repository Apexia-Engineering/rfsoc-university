// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// gain: y = x * g, with one clock of latency.
//   x, y  signed 16-bit samples
//   g     signed Q2.14: 16384 means 1.0, and the range is -2.0 to just under +2.0
//
//   - Round to the nearest output step. Exactly half a step rounds up.
//   - If the result does not fit, hold at 32767 or -32768. Never wrap around.
//
// This version passes a test at a gain of 1.0. Three things are missing or wrong.

module gain (
    input  logic               clk,
    input  logic signed [15:0] x,
    input  logic        [15:0] g,
    output logic signed [15:0] y
);

  logic signed [31:0] product;  // Q2.14 times a whole number: 14 bits after the point

  assign product = x * g;

  always_ff @(posedge clk) begin
    y <= product[29:14];
  end

endmodule
