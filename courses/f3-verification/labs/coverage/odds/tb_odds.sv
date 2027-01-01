// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Random vectors for abs16, which is wrong for one input out of 65,536.
//   +n=10000  vectors per run     +seed=1  where the random numbers start
`timescale 1ns / 1ps
module tb_odds;
    logic               clk = 1'b0;
    logic signed [15:0] x, y;
    int                 n, seed, first, stream;

    always #5 clk = ~clk;

    abs16 dut (.*);

    initial begin
        if (!$value$plusargs("n=%d", n)) n = 10000;
        if (!$value$plusargs("seed=%d", seed)) seed = 1;
        stream = seed;
        for (int k = 1; k <= n; k++) begin
            x <= 16'($random(stream));
            @(posedge clk);
            #1;
            if (y < 0) begin                // an absolute value is never negative
                $display("seed %0d: FAIL at vector %0d, abs(%0d) = %0d", seed, k, x, y);
                $finish;
            end
        end
        $display("seed %0d: PASS, %0d vectors", seed, n);
        $finish;
    end
endmodule
