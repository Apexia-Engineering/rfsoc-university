// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// pipe_valid: y = (a + b) * c with a register after each step, and a valid bit that keeps pace.
// RFSoC University, F4 module 9. tools/check_waves.py simulates this file to prove the
// answer to the pipeline timing puzzle.

module pipe_valid (
    input  logic       clk,
    input  logic       rst,
    input  logic       in_valid,
    input  logic [3:0] a,
    input  logic [3:0] b,
    input  logic [3:0] c,
    output logic [3:0] c1,        // c, held back one clock so it meets its own sum
    output logic       out_valid,
    output logic [8:0] y
);
    logic [4:0] sum;
    logic       v1;

    always_ff @(posedge clk) begin
        sum       <= 5'(a) + 5'(b);
        c1        <= c;
        v1        <= in_valid && !rst;
        y         <= 9'(sum) * 9'(c1);
        out_valid <= v1 && !rst;
    end
endmodule
