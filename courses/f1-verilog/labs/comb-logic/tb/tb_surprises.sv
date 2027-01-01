// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// tb_surprises: four small blocks that simulate in a way the hardware does not behave.
// F1 module 3 explains each line this prints.

`timescale 1ns / 1ps

module tb_surprises;

  logic       sel;
  logic [7:0] a, b;

  // 1. An old-style block that forgot sel in its list
  logic [7:0] y_list;
  always @(a or b) y_list = sel ? a : b;

  // 2. The same choice, with the list left to the tool
  logic [7:0] y_comb;
  always_comb y_comb = sel ? a : b;

  // 3. The same choice again, written with if
  logic [7:0] y_if;
  always_comb begin
    if (sel) y_if = a;
    else y_if = b;
  end

  // 4. Nothing in this block ever changes, so always @* never runs. always_comb runs at time 0
  logic [7:0] k_star, k_comb;
  always @* k_star = 8'h5A;
  always_comb k_comb = 8'h5A;

  initial begin
    $display("time  sel   a   b   y_list  y_comb  y_if");
    $monitor("%3d ns   %b  %h  %h       %h      %h    %h", $time, sel, a, b, y_list, y_comb, y_if);
    a = 8'h0A; b = 8'hB0; sel = 1'b0;
    #10 sel = 1'b1;    // only sel changes
    #10 a = 8'h0C;     // now a changes too
    #10 sel = 1'b0;
    #10 sel = 1'bx;    // nobody knows what sel is
    #10 $display("constant: always @* gives %h, always_comb gives %h", k_star, k_comb);
    $finish;
  end

endmodule
