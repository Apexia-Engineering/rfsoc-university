// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// tb_hello: drives peak_hold with six samples and prints what it sees.
// Nothing here is checked: this file is for reading and running by hand in F1 module 1.

`timescale 1ns / 1ps

module tb_hello;

  logic       clk = 1'b0;
  logic       rst = 1'b0;
  logic [7:0] x = 8'd0;
  logic       bigger;
  logic [7:0] peak;

  peak_hold dut (
      .clk   (clk),
      .rst   (rst),
      .x     (x),
      .bigger(bigger),
      .peak  (peak)
  );

  always #5 clk = ~clk;  // a 10 ns period: rising edges at 5, 15, 25 ns and so on

  initial begin
    $display("time  rst    x  bigger  peak");
    $monitor("%3d ns  %b  %3d       %b   %3d", $time, rst, x, bigger, peak);
    #2 x = 8'd20;  // no reset yet
    #10 rst = 1'b1;
    #10 rst = 1'b0;
    #10 x = 8'd50;
    #10 x = 8'd30;
    #10 x = 8'd90;
    #10 $finish;
  end

endmodule
