// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Power of each bin: re * re + im * im, exact, 48 bits unsigned with 44 fraction bits.
// Latency 5 clocks.

`default_nettype none

module power_calc (
  input  wire logic               clk,
  input  wire logic               rst,
  input  wire logic               in_valid,
  input  wire logic               in_sof,
  input  wire logic signed [23:0] in_re,
  input  wire logic signed [23:0] in_im,
  output logic                    out_valid,
  output logic                    out_sof,
  output logic [47:0]             out_power
);

  localparam int LATENCY = 5;
  logic [LATENCY-1:0] valid, sof;

  always_ff @(posedge clk) begin
    valid <= {valid[LATENCY-2:0], in_valid};
    sof   <= {sof[LATENCY-2:0], in_sof};
    if (rst) begin
      valid <= '0;
      sof   <= '0;
    end
  end
  assign out_valid = valid[LATENCY-1];
  assign out_sof   = sof[LATENCY-1];

  logic [47:0] sq_re, sq_im;
  square24 u_re (.clk(clk), .x(in_re), .y(sq_re));
  square24 u_im (.clk(clk), .x(in_im), .y(sq_im));

  always_ff @(posedge clk) out_power <= sq_re + sq_im;

endmodule

`default_nettype wire
