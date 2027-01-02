// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// tb_measure: a 1.2288 MHz square wave measured with a 100 MHz clock, as on a real bench.
// The two are not related, so no whole number of clocks fits into a period.

`timescale 1ns / 1ps

module tb_measure;

  localparam real HALF_NS = 1000.0 / (2.0 * 1.2288);  // half a period of 1.2288 MHz

  logic clk = 1'b0;
  logic rst = 1'b1;
  logic sig = 1'b0;
  always #5 clk = ~clk;
  always #(HALF_NS) sig = ~sig;

  // sig comes from outside, so it passes two flip-flops before the meter may use it
  logic meta, sync;
  always_ff @(posedge clk) begin
    meta <= sig;
    sync <= meta;
  end

  logic [15:0] period;
  logic        valid;
  period_meter dut (.clk(clk), .rst(rst), .sig(sync), .period(period), .valid(valid));

  int readings = 0;
  int total = 0;

  initial begin
    repeat (4) @(negedge clk);
    rst = 1'b0;
    $write("first readings:");
    while (readings < 1000) begin
      @(negedge clk);
      if (valid) begin
        readings++;
        total += int'(period);
        if (readings <= 12) $write(" %0d", period);
      end
    end
    $display("");
    $display("average of %0d readings: %.3f clocks", readings, real'(total) / readings);
    $display("that is %.4f MHz", 100.0 * readings / total);
    $finish;
  end

endmodule
