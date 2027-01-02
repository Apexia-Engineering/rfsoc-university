// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// tb_race: two registers in a row, each in its own always block. q should be d, two clocks late.
// The pairs differ only in = against <=, and in which block stands first in the file.

`timescale 1ns / 1ps

module tb_race;

  logic clk = 1'b0;
  logic d = 1'b0;
  always #5 clk = ~clk;  // rising edges at 5, 15, 25 ns and so on

  // Blocking assignments, the writer of p1 first
  logic p1, q1;
  always @(posedge clk) p1 = d;
  always @(posedge clk) q1 = p1;

  // The same two blocks, the reader of p2 first
  logic p2, q2;
  always @(posedge clk) q2 = p2;
  always @(posedge clk) p2 = d;

  // Nonblocking assignments, the writer first
  logic p3, q3;
  always_ff @(posedge clk) p3 <= d;
  always_ff @(posedge clk) q3 <= p3;

  // Nonblocking assignments, the reader first
  logic p4, q4;
  always_ff @(posedge clk) q4 <= p4;
  always_ff @(posedge clk) p4 <= d;

  initial begin
    #27;  // three edges with d low
    $display("after edge   d   = writer first   = reader first   <= writer first   <= reader first");
    for (int k = 0; k < 4; k++) begin
      d = (k == 0);  // one clock wide
      @(posedge clk);
      #2 $display("%6d       %b        %b                %b                 %b                 %b", k, d, q1, q2, q3, q4);
    end
    $finish;
  end

endmodule
