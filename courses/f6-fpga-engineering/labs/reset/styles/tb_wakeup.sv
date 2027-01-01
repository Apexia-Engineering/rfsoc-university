// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Show the first clocks of the pipeline whose data has no reset.

`timescale 1ns / 1ps

module tb_wakeup;
  logic clk, rst, in_valid, out_valid;
  logic [15:0] in_data, out_data;

  pipe dut (.*);

  always #5 clk = ~clk;

  initial begin
    clk = 1'b0;
    rst = 1'b1;
    in_valid = 1'b0;
    in_data = 'x;
    $display("clock  rst  out_valid  out_data");
    for (int k = 0; k < 9; k++) begin
      if (k == 2) rst = 1'b0;
      if (k >= 2) begin
        in_valid = 1'b1;
        in_data  = 16'h1000 + 16'(k);
      end
      @(posedge clk);
      #1 $display("%5d  %b    %b          %h", k, rst, out_valid, out_data);
    end
    $finish(0);
  end
endmodule
