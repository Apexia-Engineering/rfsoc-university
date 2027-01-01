// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The P + 1 fixed filters of a Farrow structure, in transposed form, on one real stream.
//
// branch p is row p of farrow_pkg filtering the samples, kept with 4 extra fraction bits (Q5.19,
// 24 bits) and packed with branch 0 in the low bits. mu travels with its sample: out_mu belongs to
// the same output sample as out_b. Latency is 3 clocks.
module farrow_branches
  import farrow_pkg::*;
(
    input  logic                     clk,
    input  logic                     rst,
    input  logic                     in_valid,
    input  logic signed [      15:0] in_x,
    input  logic signed [      15:0] in_mu,
    output logic                     out_valid,
    output logic        [(P+1)*24-1:0] out_b,
    output logic signed [      15:0] out_mu
);

  logic signed [37:0] product[P+1][N], sum[P+1][N+1];
  logic signed [15:0] mu1, mu2;
  logic [1:0] valid;

  always_ff @(posedge clk) begin
    if (in_valid) begin
      mu1 <= in_mu;
      for (int p = 0; p <= P; p++)
        for (int k = 0; k < N; k++) product[p][k] <= 38'(in_x) * 38'($signed(C[((P-p)*N+N-1-k)*18+:18]));
    end

    // Transposed form: tap k adds its product to what tap k + 1 had one sample ago.
    if (valid[0]) begin
      mu2 <= mu1;
      for (int p = 0; p <= P; p++)
        for (int k = 0; k < N; k++) sum[p][k] <= product[p][k] + sum[p][k+1];  // sum[p][N] stays 0
    end

    // 16 fraction bits in the taps, 4 kept: drop 12, rounding half up
    for (int p = 0; p <= P; p++) out_b[24*p+:24] <= 24'((sum[p][0] + 38'sd2048) >>> 12);
    out_mu    <= mu2;
    valid     <= {valid[0], in_valid};
    out_valid <= valid[1];

    if (rst) begin
      valid     <= '0;
      out_valid <= 1'b0;
      for (int p = 0; p <= P; p++) begin
        for (int k = 0; k < N; k++) product[p][k] <= '0;
        for (int k = 0; k <= N; k++) sum[p][k] <= '0;
      end
    end
  end

endmodule
