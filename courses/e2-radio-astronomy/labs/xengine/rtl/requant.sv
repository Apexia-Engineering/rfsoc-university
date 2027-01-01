// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Scale a wide complex sample and round it to a few bits.
//
//   coef      unsigned gain. The output is re * coef / 2**SHIFT, rounded to the nearest integer.
//   q_re/im   W bits, from -(2**(W-1) - 1) to +(2**(W-1) - 1). The most negative code is never used:
//             the range is then the same on both sides, and clipped noise has no offset.
//   clip      1 when either part was too large. Count these: they tell you whether the level is right.
//
// Two clocks from in_valid to out_valid. chan0 travels with its sample.
module requant #(
    parameter int IN_W   = 18,
    parameter int COEF_W = 16,
    parameter int SHIFT  = 16,
    parameter int W      = 4
) (
    input  logic                     clk,
    input  logic                     rst,
    input  logic        [COEF_W-1:0] coef,
    input  logic                     in_valid,
    input  logic                     in_chan0,
    input  logic signed [  IN_W-1:0] in_re,
    input  logic signed [  IN_W-1:0] in_im,
    output logic                     out_valid,
    output logic                     out_chan0,
    output logic signed [     W-1:0] q_re,
    output logic signed [     W-1:0] q_im,
    output logic                     clip
);

  localparam int PW = IN_W + COEF_W + 1;
  localparam logic signed [PW-1:0] HALF = PW'(1) <<< (SHIFT - 1);
  localparam logic signed [PW-1:0] TOP = PW'((1 << (W - 1)) - 1);

  logic signed [PW-1:0] p_re, p_im, r_re, r_im;
  logic v1, c1;

  // TASK 1: this rounds down, always. Round to the nearest: add HALF before the shift.
  assign r_re = p_re >>> SHIFT;
  assign r_im = p_im >>> SHIFT;

  function automatic signed [W-1:0] limit(input signed [PW-1:0] x);
    // TASK 2: this keeps the low bits, so a value that is too large wraps to the other sign.
    // Return +TOP or -TOP instead when x is outside that range.
    limit = W'(x);
  endfunction

  always_ff @(posedge clk) begin
    p_re      <= in_re * $signed({1'b0, coef});
    p_im      <= in_im * $signed({1'b0, coef});
    v1        <= in_valid;
    c1        <= in_chan0;
    q_re      <= limit(r_re);
    q_im      <= limit(r_im);
    clip      <= v1 && (r_re > TOP || r_re < -TOP || r_im > TOP || r_im < -TOP);
    out_valid <= v1;
    out_chan0 <= c1;
    if (rst) begin
      v1        <= 1'b0;
      out_valid <= 1'b0;
      clip      <= 1'b0;
    end
  end

endmodule
