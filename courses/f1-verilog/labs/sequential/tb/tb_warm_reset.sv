// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// tb_warm_reset: a word counter whose author forgot one line in the reset.
// The starting value hides it, until the design is reset while it is running.

`timescale 1ns / 1ps

module word_counter (
    input  logic       clk,
    input  logic       rst,
    input  logic       word,
    output logic       busy,
    output logic [7:0] count
);

  initial count = 8'd0;  // the value after the chip is configured

  always_ff @(posedge clk) begin
    if (rst) begin
      busy <= 1'b0;      // count is missing here
    end else if (word) begin
      busy  <= 1'b1;
      count <= count + 8'd1;
    end
  end

endmodule

module tb_warm_reset;

  logic clk = 1'b0;
  logic rst = 1'b1;
  logic word = 1'b0;
  logic busy;
  logic [7:0] count;
  always #5 clk = ~clk;

  word_counter dut (.clk(clk), .rst(rst), .word(word), .busy(busy), .count(count));

  task automatic send(input int n, input string label);
    rst = 1'b1;
    repeat (2) @(negedge clk);
    rst = 1'b0;
    word = 1'b1;
    repeat (n) @(negedge clk);
    word = 1'b0;
    $display("%s: sent %0d words, count = %0d", label, n, count);
  endtask

  initial begin
    send(10, "after power-up    ");
    send(10, "after a reset     ");
    send(10, "after another one ");
    $finish;
  end

endmodule
