// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Your turn. This testbench for avg4 runs, prints PASS, and proves almost nothing.
// `make test` runs it on the correct design and on eight broken copies, and lists what got by.
// Work from the specification in dut/avg4.sv, not from the broken copies.

`timescale 1ns / 1ps

module tb_avg4;

  logic               clk = 1'b0;
  logic               rst = 1'b1;
  logic               in_valid = 1'b0;
  logic signed [11:0] x = '0;
  logic               out_valid;
  logic signed [11:0] y;

  avg4 dut (.clk, .rst, .in_valid, .x, .out_valid, .y);

  always #5 clk = ~clk;  // 100 MHz

  // Put one sample on the inputs for one clock. Inputs change while the clock is low.
  task automatic send(input int value);
    in_valid = 1'b1;
    x        = 12'(value);
    @(negedge clk);
    in_valid = 1'b0;
  endtask

  initial begin
    repeat (2) @(negedge clk);
    rst = 1'b0;

    send(100);
    send(100);
    send(100);
    send(100);
    if (y != 100) $error("y = %0d, expected 100", y);

    // TODO: a model of the specification, a check in every clock, samples that reach the
    // corners, gaps between samples, a reset in the middle of a group, and an exit status
    // that says FAIL when something failed.

    $display("PASS");
    $finish;
  end

endmodule
