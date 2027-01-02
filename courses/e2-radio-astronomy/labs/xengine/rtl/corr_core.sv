// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Two inputs from two F-engines: requantize each to W bits, then cross-multiply and accumulate.
// Both inputs must carry the same channel on the same clock. clips counts samples that were too large.
module corr_core #(
    parameter int IN_W   = 18,
    parameter int COEF_W = 16,
    parameter int SHIFT  = 16,
    parameter int W      = 4,
    parameter int NCH    = 16,
    parameter int ACC_W  = 32
) (
    input  logic                           clk,
    input  logic                           rst,
    input  logic        [            15:0] acc_len,
    input  logic        [      COEF_W-1:0] coef_a,
    input  logic        [      COEF_W-1:0] coef_b,
    input  logic                           in_valid,
    input  logic                           in_chan0,
    input  logic signed [        IN_W-1:0] a_re,
    input  logic signed [        IN_W-1:0] a_im,
    input  logic signed [        IN_W-1:0] b_re,
    input  logic signed [        IN_W-1:0] b_im,
    output logic                           out_valid,
    output logic        [$clog2(NCH)-1:0]  out_chan,
    output logic signed [       ACC_W-1:0] aa,
    output logic signed [       ACC_W-1:0] bb,
    output logic signed [       ACC_W-1:0] ab_re,
    output logic signed [       ACC_W-1:0] ab_im,
    output logic        [            31:0] clips_a,
    output logic        [            31:0] clips_b
);

  logic v, c0, v_b, c0_b, clip_a, clip_b;
  logic signed [W-1:0] qa_re, qa_im, qb_re, qb_im;

  requant #(
      .IN_W(IN_W),
      .COEF_W(COEF_W),
      .SHIFT(SHIFT),
      .W(W)
  ) qa (
      .clk(clk),
      .rst(rst),
      .coef(coef_a),
      .in_valid(in_valid),
      .in_chan0(in_chan0),
      .in_re(a_re),
      .in_im(a_im),
      .out_valid(v),
      .out_chan0(c0),
      .q_re(qa_re),
      .q_im(qa_im),
      .clip(clip_a)
  );

  requant #(
      .IN_W(IN_W),
      .COEF_W(COEF_W),
      .SHIFT(SHIFT),
      .W(W)
  ) qb (
      .clk(clk),
      .rst(rst),
      .coef(coef_b),
      .in_valid(in_valid),
      .in_chan0(in_chan0),
      .in_re(b_re),
      .in_im(b_im),
      .out_valid(v_b),
      .out_chan0(c0_b),
      .q_re(qb_re),
      .q_im(qb_im),
      .clip(clip_b)
  );

  xeng #(
      .W(W),
      .NCH(NCH),
      .ACC_W(ACC_W)
  ) x (
      .clk(clk),
      .rst(rst),
      .acc_len(acc_len),
      .in_valid(v),
      .in_chan0(c0),
      .a_re(qa_re),
      .a_im(qa_im),
      .b_re(qb_re),
      .b_im(qb_im),
      .out_valid(out_valid),
      .out_chan(out_chan),
      .aa(aa),
      .bb(bb),
      .ab_re(ab_re),
      .ab_im(ab_im)
  );

  always_ff @(posedge clk) begin
    clips_a <= rst ? '0 : clips_a + 32'(clip_a);
    clips_b <= rst ? '0 : clips_b + 32'(clip_b);
  end

endmodule
