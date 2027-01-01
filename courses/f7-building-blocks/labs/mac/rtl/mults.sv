// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Multipliers for `make report`: what fits in a DSP48E2 and what does not. RFSoC University, F7 module 5.

// A_W x B_W signed multiplier with the three registers a DSP48E2 wants: inputs, product, output.
module mult_reg #(
    parameter int A_W = 27,
    parameter int B_W = 18
) (
    input  logic                       clk,
    input  logic signed [     A_W-1:0] a,
    input  logic signed [     B_W-1:0] b,
    output logic signed [A_W+B_W-1:0] p
);
  logic signed [A_W-1:0] a1;
  logic signed [B_W-1:0] b1;
  logic signed [A_W+B_W-1:0] m2;
  always_ff @(posedge clk) begin
    a1 <= a;
    b1 <= b;
    m2 <= a1 * b1;
    p  <= m2;
  end
endmodule

// The same multiplier with an asynchronous reset. The DSP48E2's registers only have a
// synchronous one, so these have to stay outside it.
module mult_async #(
    parameter int A_W = 27,
    parameter int B_W = 18
) (
    input  logic               clk,
    input  logic               arst,
    input  logic signed [A_W-1:0] a,
    input  logic signed [B_W-1:0] b,
    output logic signed [A_W+B_W-1:0] p
);
  logic signed [A_W-1:0] a1;
  logic signed [B_W-1:0] b1;
  logic signed [A_W+B_W-1:0] m2;
  always_ff @(posedge clk or posedge arst)
    if (arst) begin
      a1 <= '0;
      b1 <= '0;
      m2 <= '0;
      p  <= '0;
    end else begin
      a1 <= a;
      b1 <= b;
      m2 <= a1 * b1;
      p  <= m2;
    end
endmodule
