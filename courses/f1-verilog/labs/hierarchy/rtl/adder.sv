// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// adder: two unsigned numbers of WIDTH bits, and a sum one bit wider so it can never overflow.
// Given; you do not need to change it.

module adder #(
    parameter int WIDTH = 8
) (
    input  logic [WIDTH-1:0] a,
    input  logic [WIDTH-1:0] b,
    output logic [  WIDTH:0] sum
);

  assign sum = a + b;

endmodule
