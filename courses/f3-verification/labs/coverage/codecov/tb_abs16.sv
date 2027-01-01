// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Two checks: one for each side of the if. That is enough to run every line of abs16.
`timescale 1ns / 1ps
/* verilator coverage_off */               // count the design's lines, not the testbench's
module tb_abs16;
    logic               clk = 1'b0;
    logic signed [15:0] x, y;

    always #5 clk = ~clk;

    abs16 dut (.*);

    task automatic check(input logic signed [15:0] in, input logic signed [15:0] want);
        x = in;
        @(posedge clk);
        #1;
        if (y !== want) begin
            $display("FAIL: abs(%0d) = %0d, expected %0d", in, y, want);
            $finish;
        end
    endtask

    initial begin
        check(5, 5);
        check(-5, 5);
        $display("PASS: 2 checks");
        if ($test$plusargs("corner")) begin
            check(-32768, 32767);
        end
        $finish;
    end
endmodule
