// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Clocks the S6 smoke-test filter with a running number and reports a checksum. Icarus runs this.
`timescale 1ns/1ps
module tb_speed;
  parameter integer SAMPLES = 1000;
  reg clk = 1'b0, reset = 1'b1;
  reg signed [15:0] x = 16'sd0;
  wire signed [15:0] y;
  wire ce_out, validOut;
  reg [31:0] total = 32'd0;
  integer n;
  fir_core dut (.clk(clk), .reset(reset), .clk_enable(1'b1), .x(x), .validIn(!reset),
                .ce_out(ce_out), .y(y), .validOut(validOut));
  initial begin
    #1 clk = 1'b1;                        // one edge in reset clears every register
    #1 clk = 1'b0;
    #1 reset = 1'b0;
    for (n = 0; n < SAMPLES; n = n + 1) begin
      #1 clk = 1'b1;
      #1 clk = 1'b0;
      total = total + {{16{y[15]}}, y};
      x = x + 16'sd12345;
    end
    $display("%0d", $signed(total));
    $finish(0);
  end
endmodule
