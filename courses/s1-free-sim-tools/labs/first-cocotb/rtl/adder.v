// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// adder: two 4-bit inputs, one 5-bit sum. The circuit for your first cocotb test.

`timescale 1ns / 1ps

module adder (
    input  wire [3:0] a,
    input  wire [3:0] b,
    output wire [4:0] sum
);

  assign sum = a + b;

endmodule
