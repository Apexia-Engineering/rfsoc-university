// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// peak_meter: the largest |x| in every window of 2**LOG2_N valid samples.
// RFSoC University, F6 module 1. peak_valid is high for one clock when a
// window ends, and peak holds that window's result until the next one.
module peak_meter #(
    parameter int WIDTH  = 16,
    parameter int LOG2_N = 4
) (
    input  logic             clk,
    input  logic             rst,        // synchronous, active high
    input  logic             valid,
    input  logic [WIDTH-1:0] x,          // signed
    output logic [WIDTH-1:0] peak,       // unsigned
    output logic             peak_valid
);

  logic [ WIDTH-1:0] mag;
  logic              mag_v;
  logic [ WIDTH-1:0] best;
  logic [ WIDTH-1:0] larger;
  logic [LOG2_N-1:0] count;

  assign larger = (mag > best) ? mag : best;

  always_ff @(posedge clk) begin
    // Stage 1: the magnitude. -32768 becomes 32768, which fits because mag is unsigned.
    mag        <= x[WIDTH-1] ? -x : x;
    mag_v      <= valid;

    // Stage 2: keep the larger of this sample and the best so far.
    peak_valid <= 1'b0;
    if (mag_v) begin
      best  <= larger;
      count <= count + 1'b1;
      if (&count) begin
        peak       <= larger;
        peak_valid <= 1'b1;
        best       <= '0;
      end
    end

    if (rst) begin
      mag_v      <= 1'b0;
      best       <= '0;
      count      <= '0;
      peak       <= '0;
      peak_valid <= 1'b0;
    end
  end

endmodule
