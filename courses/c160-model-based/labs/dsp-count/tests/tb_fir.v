// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// An impulse of 1 must bring the coefficients out in order, whatever the structure.
`timescale 1ns/1ps
module tb_fir;
  parameter integer SYM = 0;
  reg clk = 1'b0;
  reg signed [15:0] x = 16'sd0;
  reg [255:0] h;
  wire signed [36:0] y;
  integer k, errors, first;
  fir_types #(.SYMMETRIC(SYM)) dut (.clk(clk), .x(x), .h(h), .y(y));
  always #5 clk = ~clk;
  function signed [15:0] coeff(input integer i);
    coeff = (i < 8) ? 100 * i - 333 : 100 * (15 - i) - 333;      // symmetric, none zero
  endfunction
  initial begin
    for (k = 0; k < 16; k = k + 1) h[16*k +: 16] = coeff(k);
    repeat (80) @(negedge clk);
    x = 16'sd1;
    @(negedge clk) x = 16'sd0;
    first = 0;
    while (y === 37'sd0 && first < 100) begin @(negedge clk) first = first + 1; end
    errors = 0;
    for (k = 0; k < 16; k = k + 1) begin
      if (y !== coeff(k)) errors = errors + 1;
      @(negedge clk);
    end
    if (y !== 37'sd0) errors = errors + 1;
    $display("SYM=%0d latency %0d errors %0d", SYM, first, errors);
    $finish(0);
  end
endmodule
