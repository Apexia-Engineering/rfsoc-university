// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Farrow fractional delay on one real stream: in_x leaves delayed by N / 2 + mu samples, with a
// new mu for every sample if you like. Use two of them for I and Q.
module farrow
  import farrow_pkg::*;
(
    input  logic               clk,
    input  logic               rst,
    input  logic               in_valid,
    input  logic signed [15:0] in_x,
    input  logic signed [15:0] in_mu,
    output logic               out_valid,
    output logic signed [15:0] out_y
);

  logic b_valid;
  logic [(P+1)*24-1:0] b;
  logic signed [15:0] b_mu;

  farrow_branches u_branches (
      .clk,
      .rst,
      .in_valid,
      .in_x,
      .in_mu,
      .out_valid(b_valid),
      .out_b    (b),
      .out_mu   (b_mu)
  );

  farrow_horner u_horner (
      .clk,
      .rst,
      .in_valid(b_valid),
      .in_b    (b),
      .in_mu   (b_mu),
      .out_valid,
      .out_y
  );

endmodule
