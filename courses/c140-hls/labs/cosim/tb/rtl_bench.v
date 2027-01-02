// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The RTL half of cosim.py. It plays back the inputs the C simulation saved, one run for each
// call of the function, and writes down the results, the latency and the interval.
`timescale 1ns / 1ps
module rtl_bench;
  parameter RUNS = 1;
  parameter BUG = 0;
  reg ap_clk = 0, ap_rst = 1, ap_start = 0;
  wire ap_done, ap_idle, ap_ready, i_ce, q_ce;
  wire [9:0] i_addr, q_addr;
  reg signed [15:0] i_q, q_q;
  wire [41:0] ap_return;
  reg [31:0] memory[0:1024*RUNS-1];
  integer run, clock, began, previous, f;

  energy #(.BUG(BUG)) dut (
      .ap_clk(ap_clk), .ap_rst(ap_rst), .ap_start(ap_start), .ap_done(ap_done), .ap_idle(ap_idle), .ap_ready(ap_ready),
      .i_in_address0(i_addr), .i_in_ce0(i_ce), .i_in_q0(i_q), .q_in_address0(q_addr), .q_in_ce0(q_ce), .q_in_q0(q_q),
      .ap_return(ap_return));

  always #5 ap_clk = ~ap_clk;
  always @(posedge ap_clk) clock = clock + 1;
  always @(posedge ap_clk) if (i_ce) i_q <= memory[1024*run+i_addr][15:0];
  always @(posedge ap_clk) if (q_ce) q_q <= memory[1024*run+q_addr][31:16];

  initial begin
    $readmemh("inputs.hex", memory);
    f = $fopen("outputs.txt", "w");
    clock = 0;
    previous = -1;
    repeat (4) @(negedge ap_clk);
    ap_rst = 0;
    ap_start = 1;  // stays high: the next run starts as soon as the kernel can take it
    for (run = 0; run < RUNS; run = run + 1) begin
      began = clock;
      while (!ap_done) @(negedge ap_clk);
      if (run == RUNS - 1) ap_start = 0;
      $fdisplay(f, "%0d %0d %0d", ap_return, clock - began, previous < 0 ? 0 : began - previous);
      previous = began;
      @(negedge ap_clk);
    end
    $fclose(f);
    $finish(0);
  end
endmodule
