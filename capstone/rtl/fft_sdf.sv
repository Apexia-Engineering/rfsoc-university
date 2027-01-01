// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Streaming N-point FFT: log2(N) radix-2 stages in a row, one sample per clock,
// frames back to back. Every stage halves its result, so the output is DFT / N
// and no 16-bit sample can overflow it, whatever the window (up to 1.0).
//
// Format in and out: 24-bit Q2.22. The bit above 1.0 is there because a complex
// sample of size up to sqrt(2) can be turned until all of it is in I or in Q.
//
// The output comes in bit-reversed order: output number m is bin reverse(m).
// The averager writes each one to its own address, so nothing has to reorder it.

`default_nettype none

module fft_sdf #(
  parameter int N = 4096                             // a power of two, 16 or more
) (
  input  wire logic               clk,
  input  wire logic               rst,
  input  wire logic               in_valid,
  input  wire logic               in_sof,
  input  wire logic signed [23:0] in_re,
  input  wire logic signed [23:0] in_im,
  output logic                    out_valid,
  output logic                    out_sof,
  output logic signed [23:0]      out_re,
  output logic signed [23:0]      out_im
);

  localparam int STAGES = $clog2(N);

  logic [STAGES:0]    valid, sof;
  logic signed [23:0] re [0:STAGES];
  logic signed [23:0] im [0:STAGES];

  assign valid[0] = in_valid;
  assign sof[0]   = in_sof;
  assign re[0]    = in_re;
  assign im[0]    = in_im;

  generate
    for (genvar s = 0; s < STAGES; s++) begin : g_stage
      localparam int L = N >> s;
      if (L >= 8) begin : g_mult
        fft_stage #(.L(L)) u_stage (
          .clk(clk), .rst(rst),
          .in_valid(valid[s]), .in_sof(sof[s]), .in_re(re[s]), .in_im(im[s]),
          .out_valid(valid[s+1]), .out_sof(sof[s+1]), .out_re(re[s+1]), .out_im(im[s+1])
        );
      end else begin : g_last
        fft_stage_last #(.L(L)) u_stage (
          .clk(clk), .rst(rst),
          .in_valid(valid[s]), .in_sof(sof[s]), .in_re(re[s]), .in_im(im[s]),
          .out_valid(valid[s+1]), .out_sof(sof[s+1]), .out_re(re[s+1]), .out_im(im[s+1])
        );
      end
    end
  endgenerate

  assign out_valid = valid[STAGES];
  assign out_sof   = sof[STAGES];
  assign out_re    = re[STAGES];
  assign out_im    = im[STAGES];

endmodule

`default_nettype wire
