// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Horner's rule for the Farrow structure: y = (((b4 mu + b3) mu + b2) mu + b1) mu + b0.
//
// in_b holds b0 in the low 24 bits, b1 in the next 24, and so on (Q5.19). mu is Q0.16, from -0.5
// to just under 0.5. Each step is acc = b[p] + round(acc * mu / 2**16), rounding half up. At the
// end, drop the 4 extra fraction bits (half up) and clamp to 16 bits.
//
// mu and the branches change on every sample. Each step is registered, so a step that is s clocks
// down the line needs the mu and the b[p] that are s clocks old. Any latency is fine, as long as
// out_valid marks the right output.
module farrow_horner
  import farrow_pkg::*;
(
    input  logic                       clk,
    input  logic                       rst,
    input  logic                       in_valid,
    input  logic        [(P+1)*24-1:0] in_b,
    input  logic signed [        15:0] in_mu,
    output logic                       out_valid,
    output logic signed [        15:0] out_y
);

  function automatic logic signed [15:0] last_step(input logic signed [23:0] acc);
    logic signed [23:0] r;
    r = (acc + 24'sd8) >>> 4;
    if (r > 24'sd32767) return 16'sh7fff;
    if (r < -24'sd32768) return 16'sh8000;
    return r[15:0];
  endfunction

  logic signed [23:0] acc[P+1];
  logic signed [39:0] product[P+1];
  logic signed [15:0] mu[2*P+1];
  logic [(P+1)*24-1:0] b[2*P+1];
  logic [2*P:0] valid;

  always_ff @(posedge clk) begin
    // delay lines: mu[s] and b[s] are s clocks older than mu[0] and b[0]
    mu[0] <= in_mu;
    b[0]  <= in_b;
    for (int s = 1; s <= 2 * P; s++) begin
      mu[s] <= mu[s-1];
      b[s]  <= b[s-1];
    end

    acc[0]     <= $signed(in_b[24*P+:24]);
    product[0] <= '0;

    for (int s = 1; s <= P; s++) begin
      // two clocks per step: multiply, then add
      product[s] <= 40'(acc[s-1]) * 40'(mu[2*s-2]);
      acc[s]     <= $signed(b[2*s-1][24*(P-s)+:24]) + 24'((product[s] + 40'sd32768) >>> 16);
    end

    out_y     <= last_step(acc[P]);
    valid     <= {valid[2*P-1:0], in_valid};
    out_valid <= valid[2*P];

    if (rst) begin
      valid     <= '0;
      out_valid <= 1'b0;
    end
  end

endmodule
