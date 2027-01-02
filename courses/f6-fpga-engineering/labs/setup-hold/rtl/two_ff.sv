// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// two_ff: three flip-flops in a row, with real delays on the data and on the clock.
// RFSoC University, F6 module 11. A simulation model, not for synthesis.
//
// Each flip-flop checks its own setup and hold time. When the data moves too close
// to the clock edge, q goes to X for the rest of the cycle. The testbench counts
// the bits that come out wrong. sweep.py runs it at many clock periods.

`timescale 1ps / 1ps

module timed_ff #(
    parameter int TSU = 30,
    parameter int TH  = 50,
    parameter int TCQ = 80
) (
    input  logic clk,
    input  logic d,
    output logic q
);
  time d_moved;
  logic sampled, bad;

  initial begin
    q       = 1'b0;
    d_moved = 0;
  end

  always @(d) d_moved = $time;

  always @(posedge clk) begin
    sampled = d;
    bad     = d_moved != 0 && $time - d_moved < TSU;  // it moved just before the edge
    #(TH);
    if ($time - d_moved < TH) bad = 1'b1;             // or just after it
    #(TCQ - TH) q = bad ? 1'bx : sampled;
  end
endmodule

module two_ff #(
    parameter int DATA_PS = 2760,  // logic and wires between the flip-flops
    parameter int SKEW_PS = 0      // how much later each clock pin is than the one before
) (
    input  logic       clk,
    input  logic       d,
    output logic [2:0] q
);
  logic clk1, clk2, d1, d2;

  always @(clk) clk1 <= #(SKEW_PS) clk;
  always @(clk1) clk2 <= #(SKEW_PS) clk1;
  always @(q[0]) d1 <= #(DATA_PS) q[0];
  always @(q[1]) d2 <= #(DATA_PS) q[1];

  initial begin
    d1 = 1'b0;
    d2 = 1'b0;
  end

  timed_ff ff0 (.clk(clk),  .d(d),  .q(q[0]));
  timed_ff ff1 (.clk(clk1), .d(d1), .q(q[1]));
  timed_ff ff2 (.clk(clk2), .d(d2), .q(q[2]));
endmodule

module tb_two_ff;
  parameter int PERIOD_PS = 3255;
  parameter int DATA_PS = 2760;
  parameter int SKEW_PS = 0;
  parameter int CYCLES = 1000;

  logic clk, d;
  logic [2:0] q;
  int wrong;
  int   state = 7;
  logic [3:0] sent;  // the last bits sent, newest first

  two_ff #(.DATA_PS(DATA_PS), .SKEW_PS(SKEW_PS)) dut (.*);

  initial begin
    clk   = 1'b0;
    d     = 1'b0;
    sent  = '0;
    wrong = 0;
    for (int k = 0; k < CYCLES; k++) begin
      #(PERIOD_PS / 2) clk = 1'b1;
      #(PERIOD_PS - PERIOD_PS / 2 - 200) ;
      // Just before new data: q[2] should be the bit sent three edges ago.
      if (k > 4 && q[2] !== sent[2]) wrong++;
      d    = $random(state);
      sent = {sent[2:0], d};
      #(200) clk = 1'b0;
    end
    $display("%0d %0d", wrong, CYCLES - 5);
    $finish(0);
  end
endmodule
