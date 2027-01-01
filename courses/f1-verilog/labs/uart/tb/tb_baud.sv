// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Sends random bytes to uart_rx from a far end whose bits have any length, and prints what was
// sent and what arrived. baud_sweep.py runs it at many speeds and does the counting.
//   +bit_ps=N    the far end's bit time in picoseconds
//   +gap_ps=N    idle time between two frames
//   +bytes=N     how many bytes

`timescale 1ps / 1ps

module tb_baud;

  parameter int CLKS_PER_BIT = 16;

  logic       clk = 1'b0;
  logic       rst = 1'b1;
  logic       rx = 1'b1;
  logic       valid, frame_err;
  logic [7:0] data;
  int         bit_ps, gap_ps, bytes;
  logic [9:0] frame;

  uart_rx #(.CLKS_PER_BIT(CLKS_PER_BIT)) dut (.clk, .rst, .rx, .valid, .data, .frame_err);

  always #5000 clk = ~clk;  // 100 MHz

  always @(negedge clk) begin
    if (valid) $display("R %0t %0d", $time, data);
    if (frame_err) $display("E %0t 0", $time);
  end

  initial begin
    if (!$value$plusargs("bit_ps=%d", bit_ps)) bit_ps = CLKS_PER_BIT * 10000;
    if (!$value$plusargs("gap_ps=%d", gap_ps)) gap_ps = 0;
    if (!$value$plusargs("bytes=%d", bytes)) bytes = 100;
    repeat (4) @(negedge clk);
    rst = 1'b0;
    repeat (4) @(negedge clk);
    #1234;  // no relation to the clock
    repeat (bytes) begin
      frame = {1'b1, 8'($urandom), 1'b0};
      $display("S %0t %0d", $time, frame[8:1]);
      for (int i = 0; i < 10; i++) begin
        rx = frame[i];
        #(bit_ps);
      end
      rx = 1'b1;
      if (gap_ps != 0) #(gap_ps);
    end
    repeat (4 * CLKS_PER_BIT) @(negedge clk);
    $finish;
  end

endmodule
