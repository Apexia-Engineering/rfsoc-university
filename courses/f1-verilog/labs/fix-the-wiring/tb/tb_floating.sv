// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// tb_floating: one forgotten input, and what two simulators make of it.
// add_or_sub needs to be told which to do. The instance below never connects `sub`.

`timescale 1ns / 1ps

module add_or_sub (
    input  logic [7:0] a,
    input  logic [7:0] b,
    input  logic       sub,  // 0: a + b, 1: a - b
    output logic [8:0] y
);

  assign y = sub ? a - b : a + b;

endmodule

module tb_floating;

  logic [7:0] a = 8'd200;
  logic [7:0] b = 8'd100;
  logic [8:0] y;

  add_or_sub dut (
      .a(a),
      .b(b),
      .y(y)
  );

  initial begin
    #1 $display("a=%0d b=%0d y=%0d (bits %b)", a, b, y, y);
    $finish;
  end

endmodule
