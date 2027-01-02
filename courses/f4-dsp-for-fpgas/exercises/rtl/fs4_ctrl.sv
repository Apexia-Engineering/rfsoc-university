// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fs4_ctrl: the control half of a mixer that shifts down by a quarter of the sample rate.
// RFSoC University, F4 module 7. tools/check_waves.py simulates this file to prove the
// answer to the fs/4 timing puzzle.
//
// Multiplying by 1, -j, -1, j needs no multiplier: swap the rails, negate one, or both.

module fs4_ctrl (
    input  logic clk,
    input  logic rst,
    input  logic in_valid,
    output logic swap,      // take Q for the I output and I for the Q output
    output logic neg_i,     // then negate the I output
    output logic neg_q      // and the Q output
);
    logic [1:0] n;          // which of the four: (-j)^n

    always_ff @(posedge clk)
        if (rst)           n <= 2'd0;
        else if (in_valid) n <= n + 2'd1;

    assign swap  = n[0];
    assign neg_i = n[1];
    assign neg_q = n[1] ^ n[0];
endmodule
