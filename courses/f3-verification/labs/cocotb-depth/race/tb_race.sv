// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A testbench with a race. It holds d at 1 for one clock, ten times, so n must end at 10.
//   +define+PRINT    adds one debug line, and waits 1 ns so that it prints the settled value
//   +define+FIXED    drives d with <= instead of =
`timescale 1ns / 1ps
module tb_race;
    logic       clk = 1'b0;
    logic       rst = 1'b1;
    logic       d   = 1'b0;
    logic [7:0] n;

    always #5 clk = ~clk;

    count_ones dut (.*);

    initial begin
        @(posedge clk);
        #1 rst = 1'b0;
        repeat (10) begin
            @(posedge clk);
`ifdef PRINT
            #1 $display("%0t ps: n = %0d", $time, n);
`endif
`ifdef FIXED
            d <= 1'b1;
            @(posedge clk);
            d <= 1'b0;
`else
            d = 1'b1;
            @(posedge clk);
            d = 1'b0;
`endif
        end
        repeat (3) @(posedge clk);
        $display("%s: n = %0d, expected 10", n == 8'd10 ? "PASS" : "FAIL", n);
        $finish;
    end
endmodule
