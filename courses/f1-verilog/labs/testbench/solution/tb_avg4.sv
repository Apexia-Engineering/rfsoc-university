// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// tb_avg4: a self-checking testbench for avg4 (reference answer).
// The model below says what y and out_valid must be after every clock. The stimulus visits each
// line of the specification on purpose, then adds 4,000 random clocks.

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

  // ------------------------------------------------ the model: the specification, written again
  int errors   = 0;
  int checks   = 0;
  int averages = 0;  // how many results the model expected: proves the test was not empty
  int sum      = 0;  // samples accepted in this group, added up
  int n        = 0;  // how many of them

  // One clock: predict, let the edge pass, compare. Every clock of the test goes through here.
  task automatic step(input logic r, input logic v, input int value);
    logic want_valid;
    int   want_y;
    want_valid = 1'b0;
    want_y     = 0;
    if (r) begin
      sum = 0;
      n   = 0;
    end else if (v) begin
      sum += value;
      n++;
      if (n == 4) begin
        want_valid = 1'b1;
        want_y     = int'($floor($itor(sum) / 4.0 + 0.5));  // the definition of rounding halves up
        sum        = 0;
        n          = 0;
      end
    end

    rst      = r;
    in_valid = v;
    x        = 12'(value);
    @(negedge clk);  // the rising edge in between took the inputs; the outputs have settled

    checks++;
    if (out_valid !== want_valid) begin
      errors++;
      $display("FAIL at %0d ns: out_valid is %b, expected %b", $time, out_valid, want_valid);
    end
    if (want_valid) begin
      averages++;
      if (int'(y) !== want_y) begin
        errors++;
        $display("FAIL at %0d ns: y is %0d, expected %0d", $time, y, want_y);
      end
    end
  endtask

  task automatic group(input int a, input int b, input int c, input int d);
    step(1'b0, 1'b1, a);
    step(1'b0, 1'b1, b);
    step(1'b0, 1'b1, c);
    step(1'b0, 1'b1, d);
  endtask

  // ------------------------------------------------ the stimulus
  initial begin
    @(negedge clk);
    repeat (2) step(1'b1, 1'b0, 0);

    group(100, 100, 100, 100);
    group(1, 2, 3, 4);              // 2.5 rounds up to 3
    group(-1, -2, -3, -4);          // -2.5 rounds up to -2
    group(-3, -2, -2, -2);          // -2.25 is nearest to -2
    group(2047, 2047, 2047, 2047);  // the largest sum
    group(-2048, -2048, -2048, -2048);

    step(1'b0, 1'b1, 10);           // gaps: x changes while in_valid is low
    step(1'b0, 1'b0, 999);
    step(1'b0, 1'b1, 10);
    step(1'b0, 1'b0, -999);
    step(1'b0, 1'b1, 10);
    step(1'b0, 1'b1, 10);
    repeat (3) step(1'b0, 1'b0, 7);  // out_valid must fall on its own

    step(1'b0, 1'b1, 500);          // a reset with two samples waiting
    step(1'b0, 1'b1, 500);
    step(1'b1, 1'b1, 500);          // and a sample offered during it
    group(8, 8, 8, 8);

    repeat (4000) step($urandom_range(0, 99) == 0, $urandom_range(0, 3) != 0, $urandom_range(0, 4095) - 2048);

    if (averages < 500) begin
      errors++;
      $display("FAIL: only %0d averages were checked", averages);
    end
    if (errors != 0) $fatal(1, "FAIL: %0d errors in %0d clocks", errors, checks);
    $display("PASS: %0d clocks, %0d averages checked", checks, averages);
    $finish;
  end

  // Nothing above waits for the design, so this should never fire. Keep one anyway.
  initial begin
    #1ms;
    $fatal(1, "FAIL: the test did not finish");
  end

endmodule
