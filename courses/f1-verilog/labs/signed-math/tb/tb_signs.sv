// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// tb_signs: ten small expressions, and what SystemVerilog makes of them.
// Cover the right-hand column of the output and predict it.

`timescale 1ns / 1ps

module tb_signs;

  logic signed [7:0] a = -8'sd8;
  logic signed [7:0] big = 8'sd100;
  logic        [7:0] u = 8'd3;

  logic signed [7:0]  y8;
  logic signed [8:0]  y9;
  logic signed [15:0] y16;

  initial begin
    $display("a = -8 and big = 100 are signed, 8 bits. u = 3 is unsigned, 8 bits.");
    $display("");
    y8 = a >>> 1;               $display(" 1  y8  = a >>> 1              %6d", y8);
    y8 = a >> 1;                $display(" 2  y8  = a >> 1               %6d", y8);
    y8 = (a >>> 1) + 8'd0;      $display(" 3  y8  = (a >>> 1) + 8'd0     %6d", y8);
    y16 = a;                    $display(" 4  y16 = a                    %6d", y16);
    y16 = a[7:0];               $display(" 5  y16 = a[7:0]               %6d", y16);
    y16 = a * u;                $display(" 6  y16 = a * u                %6d", y16);
    y16 = a * signed'({1'b0, u}); $display(" 7  y16 = a * signed'({1'b0,u}) %4d", y16);
    y8 = (big + big) / 2;       $display(" 8  y8  = (big + big) / 2      %6d", y8);
    y8 = (big + big) >>> 1;     $display(" 9  y8  = (big + big) >>> 1    %6d", y8);
    y9 = big + big;             $display("10  y9  = big + big            %6d", y9);
    $display("");
    $display("a < u is %s.  a < 1 is %s.  a < 8'd1 is %s.", (a < u) ? "true" : "false", (a < 1) ? "true" : "false",
             (a < 8'd1) ? "true" : "false");
    $finish;
  end

endmodule
