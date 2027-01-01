// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// ssr_delay: delay a stream by ONE SAMPLE when four samples arrive per clock.
// RFSoC University, F4 module 10. tools/check_waves.py simulates this file to prove the
// answer to the one-sample delay puzzle. Lane 0 is the oldest sample of a word.

module ssr_delay (
    input  logic       clk,
    input  logic       rst,
    input  logic [5:0] x0,
    input  logic [5:0] x1,
    input  logic [5:0] x2,
    input  logic [5:0] x3,
    output logic [5:0] y0,
    output logic [5:0] y1,
    output logic [5:0] y2,
    output logic [5:0] y3
);
    logic [5:0] last;       // lane 3 of the word before: the sample just older than x0

    always_ff @(posedge clk)
        if (rst) begin
            last <= '0;
            {y0, y1, y2, y3} <= '0;
        end else begin
            last <= x3;
            y0   <= last;
            y1   <= x0;
            y2   <= x1;
            y3   <= x2;
        end
endmodule
