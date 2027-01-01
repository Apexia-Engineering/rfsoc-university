// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Sends a different sample every clock and prints each answer with the sample it belongs to, if
// it belongs to one. Answers must be powers of real samples, 8 apart.

`timescale 1ps/1ps
module tb_slow;
  parameter integer DELAY_PS = 0;
  localparam integer PERIOD = 3256;       // 307.2 MHz
  reg clk = 1'b0, rst = 1'b1;
  reg signed [15:0] i, q;
  wire [31:0] p;
  wire p_valid;
  integer n, k, found, answers, last, bad;

  slow_sqmag #(.DELAY_PS(DELAY_PS)) dut (.clk(clk), .rst(rst), .i(i), .q(q), .p(p), .p_valid(p_valid));
  always #(PERIOD / 2) clk = ~clk;

  function signed [15:0] si(input integer m); si = 1000 + 37 * m; endfunction
  function signed [15:0] sq(input integer m); sq = 20000 - 91 * m; endfunction

  initial begin
    i = si(0); q = sq(0);
    answers = 0; last = -1; bad = 0;
    repeat (10) @(negedge clk);
    rst = 1'b0;
    for (n = 1; n < 200; n = n + 1) begin
      i = si(n); q = sq(n);
      @(negedge clk);
      if (p_valid === 1'b1) begin
        found = -1;
        for (k = 0; k <= n; k = k + 1)
          if (p === si(k) * si(k) + sq(k) * sq(k)) found = k;
        if (found < 0) $display("answer %0d: %0d is no sample's power", answers, p);
        else $display("answer %0d: %0d is sample %0d, %0d clocks old", answers, p, found, n - found);
        // Each answer must be exactly 8 samples after the last one.
        if (found < 0 || (last >= 0 && found != last + 8)) bad = bad + 1;
        last = found;
        answers = answers + 1;
      end
    end
    $display("answers %0d wrong %0d age %0d", answers, bad, n - 1 - last);
    $finish(0);
  end
endmodule
