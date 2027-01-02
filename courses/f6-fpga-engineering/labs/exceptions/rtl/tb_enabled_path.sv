// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// tb_enabled_path: logic that takes DATA_PS, between registers that load once every
// EVERY clocks. RFSoC University, F6 module 13. Prints "wrong total".
//
// A multicycle constraint changes what the timing tool checks. It does not change
// this circuit: if the registers load too often, the answer is simply late.

`timescale 1ps / 1ps

module tb_enabled_path;
  parameter int PERIOD_PS = 3255;
  parameter int DATA_PS = 7930;
  parameter int EVERY = 4;
  parameter int LOADS = 500;

  logic clk, tick;
  logic [15:0] from, through, to, want;
  int count, wrong, total, state;

  assign tick = (count == EVERY - 1);
  always @(from) through <= #(DATA_PS) from * 16'd40503;  // any function of from

  initial begin
    clk = 1'b0;
    count = 0;
    wrong = 0;
    total = 0;
    state = 5;
    from = '0;
    through = '0;
    to = '0;
    want = '0;
    while (total < LOADS) begin
      #(PERIOD_PS / 2) clk = 1'b1;
      if (tick) begin
        to   <= through;
        want <= from * 16'd40503;
        from <= 16'($random(state));
        count <= 0;
        total++;
      end else count <= count + 1;
      #(PERIOD_PS - PERIOD_PS / 2) clk = 1'b0;
      if (total > 2 && count == 0 && to !== want) wrong++;
    end
    $display("%0d %0d", wrong, total);
    $finish(0);
  end
endmodule
