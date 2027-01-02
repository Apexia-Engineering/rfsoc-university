// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// round_sat: drop SHIFT bits and reduce to OUT_W bits. RFSoC University, F4 module 1.
//
// This starter does what a plain bit select does: it cuts the low bits off
// (truncation) and lets a value that is too big wrap. Change it so that it
//   1. rounds to nearest, with an exact half going to the even neighbour,
//   2. clamps to the largest or smallest OUT_W-bit value when the result does not fit,
//   3. raises ovf in the same cycle as a clamped output.
// Keep the latency at one clock.
module round_sat #(
    parameter int IN_W  = 16,
    parameter int SHIFT = 4,
    parameter int OUT_W = 8
) (
    input  logic                    clk,
    input  logic signed [IN_W-1:0]  din,
    output logic signed [OUT_W-1:0] dout,
    output logic                    ovf    // this sample was clamped
);
  logic signed [IN_W-1:0] q;

  always_comb q = din >>> SHIFT;  // your rounding goes here

  always_ff @(posedge clk) begin
    dout <= q[OUT_W-1:0];          // your saturation goes here
    ovf  <= 1'b0;
  end
endmodule
