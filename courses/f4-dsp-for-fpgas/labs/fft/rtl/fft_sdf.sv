// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fft_sdf: a streaming FFT of N = 2**N_LOG2 points. One complex sample goes in and
// one bin comes out on every clock, with no gaps between frames. It computes X[k] / N
// and sends the bins in bit-reversed order. RFSoC University, F4 module 6.
// Latency: N - 1 clocks of delay lines plus 3 per stage.
module fft_sdf #(
    parameter int N_LOG2 = 4                       // 3 to 6
) (
    input  logic               clk,
    input  logic               start_i,            // high with sample 0 of a frame
    input  logic signed [15:0] re_i,
    input  logic signed [15:0] im_i,
    output logic               start_o,            // high with the first output of a frame
    output logic signed [15:0] re_o,
    output logic signed [15:0] im_o
);
  logic [N_LOG2:0] start;
  logic signed [15:0] re [0:N_LOG2];
  logic signed [15:0] im [0:N_LOG2];

  assign start[0] = start_i;
  assign re[0]    = re_i;
  assign im[0]    = im_i;

  for (genvar s = 0; s < N_LOG2; s++) begin : g_stage
    // The delay halves from stage to stage: N/2, N/4 ... 1.
    sdf_stage #(.D_LOG2(N_LOG2 - 1 - s)) stage (
        .clk(clk),
        .start_i(start[s]), .re_i(re[s]), .im_i(im[s]),
        .start_o(start[s+1]), .re_o(re[s+1]), .im_o(im[s+1])
    );
  end

  assign start_o = start[N_LOG2];
  assign re_o    = re[N_LOG2];
  assign im_o    = im[N_LOG2];
endmodule
