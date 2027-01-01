// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A bad test, kept on purpose. sin(0) is 0, so the first word of the table should be 0, and this
// checks it. Run `make missing` to see what it says when the table was never loaded.

`timescale 1ns / 1ps

module tb_rom_zero;

  logic               clk = 1'b0;
  logic        [9:0]  addr = '0;
  logic signed [15:0] dout;

  sine_rom dut (.clk, .addr, .dout);

  always #5 clk = ~clk;

  initial begin
    repeat (2) @(negedge clk);
    if (dout != 0) $fatal(1, "FAIL: dout is %h", dout);
    $display("PASS: dout is %h", dout);
    $finish;
  end

endmodule
