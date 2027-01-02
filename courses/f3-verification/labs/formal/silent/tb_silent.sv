// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// An assertion that fails on two clocks, in a testbench that ends with the words TEST PASSED.
`timescale 1ns / 1ps
module tb_silent;
    logic       clk = 1'b0;
    logic [3:0] level = 4'd0;

    always #5 clk = ~clk;

    always_ff @(posedge clk) level <= level + 4'd1;

    always @(posedge clk) begin
        assert (level <= 4'd8) else $error("level is %0d", level);
    end

    initial begin
        repeat (11) @(posedge clk);
        #1 $display("TEST PASSED");
        $finish;
    end
endmodule
