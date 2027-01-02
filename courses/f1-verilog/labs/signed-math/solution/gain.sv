// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// gain: y = x * g, with one clock of latency.
//   x, y  signed 16-bit samples
//   g     signed Q2.14: 16384 means 1.0, and the range is -2.0 to just under +2.0
//
//   - Round to the nearest output step. Exactly half a step rounds up.
//   - If the result does not fit, hold at 32767 or -32768. Never wrap around.

module gain (
    input  logic               clk,
    input  logic signed [15:0] x,
    input  logic signed [15:0] g,
    output logic signed [15:0] y
);

  localparam logic signed [31:0] HALF = 32'sd8192;  // half an output step: 2^13

  logic signed [31:0] product;  // Q2.14 times a whole number: 14 bits after the point
  logic signed [17:0] rounded;  // -65536 to 65536 needs 18 bits

  assign product = x * g;
  assign rounded = 18'((product + HALF) >>> 14);

  always_ff @(posedge clk) begin
    if (rounded > 18'sd32767) begin
      y <= 16'sh7FFF;
    end else if (rounded < -18'sd32768) begin
      y <= 16'sh8000;
    end else begin
      y <= rounded[15:0];
    end
  end

endmodule
