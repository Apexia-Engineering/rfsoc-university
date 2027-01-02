// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Joins the capstone control logic to the generated chain.
//
// The control logic marks the first sample of each frame with in_sof. After the last frame of a
// run it keeps sending samples of zero, about N + 100 of them, until the result has arrived: its
// own FFT needs them to push the last frame out. The generated chain needs no push, has no
// start-of-frame input, and counts every valid sample it is given.
//
// So only whole frames go through: N samples from each in_sof, and nothing after them.

`default_nettype none

module chain_adapter #(
  parameter int N = 4096
) (
  input  wire logic               clk,
  input  wire logic               rst,               // synchronous, active high
  input  wire logic               in_valid,
  input  wire logic               in_sof,
  input  wire logic signed [15:0] in_i,
  input  wire logic signed [15:0] in_q,
  output logic                    out_valid,
  output logic                    out_sof,
  output logic [47:0]             out_power
);

  logic                 unused_ce;
  logic                 pass;
  logic [$clog2(N)-1:0] left;                          // samples of this frame still to come

  assign pass = in_valid && (in_sof || left != '0);

  always_ff @(posedge clk)
    if (rst)           left <= '0;
    else if (in_valid) left <= in_sof ? '1 : (left != '0) ? left - 1'b1 : '0;

  spectrum_chain `ifdef CHAIN_HAS_N #(.N(N)) `endif u_chain (
    .clk(clk), .reset(rst), .clk_enable(1'b1),
    .dataIn_re(in_i), .dataIn_im(in_q), .validIn(pass),
    .ce_out(unused_ce), .pwrOut(out_power), .startOut(out_sof), .validOut(out_valid)
  );

endmodule

`default_nettype wire
