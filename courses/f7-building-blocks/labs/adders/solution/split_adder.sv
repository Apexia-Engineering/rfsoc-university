// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// split_adder: a WIDTH-bit adder cut in two, so each clock period holds only half the carry chain.
// RFSoC University, F7 module 2 (reference answer).
//
//   s(n + 2) = a(n) + b(n), with the carry out in s[WIDTH]. out_valid is in_valid two clocks later.
//   WIDTH must be even.

module split_adder #(
    parameter int WIDTH = 64
) (
    input  logic             clk,
    input  logic             in_valid,
    input  logic [WIDTH-1:0] a,
    input  logic [WIDTH-1:0] b,
    output logic             out_valid,
    output logic [WIDTH:0]   s
);

  localparam int HALF = WIDTH / 2;

  logic [HALF:0]   lo1;       // low half of the sum, with its carry on top
  logic [HALF-1:0] a1, b1;    // high halves, waiting for that carry
  logic            v1 = 1'b0;

  always_ff @(posedge clk) begin
    // stage 1: add the low halves
    lo1 <= {1'b0, a[HALF-1:0]} + {1'b0, b[HALF-1:0]};
    a1  <= a[WIDTH-1:HALF];
    b1  <= b[WIDTH-1:HALF];
    v1  <= in_valid;

    // stage 2: add the high halves and the carry; the low half only waits
    s[HALF-1:0]   <= lo1[HALF-1:0];
    s[WIDTH:HALF] <= {1'b0, a1} + {1'b0, b1} + {{HALF{1'b0}}, lo1[HALF]};
    out_valid <= v1;
  end

endmodule
