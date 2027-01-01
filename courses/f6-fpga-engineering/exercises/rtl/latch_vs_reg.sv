// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// latch_vs_reg: what the gates do with "if (strobe) q = d;" and with a register.
// RFSoC University, F6 module 3. tools/check_waves.py simulates this file to
// prove the answer to the latch-vs-reg timing puzzle.
module latch_vs_reg (
    input  logic       clk,
    input  logic       strobe,
    input  logic [3:0] d,
    output logic [3:0] q_latch,
    output logic [3:0] q_reg
);

  always_latch if (strobe) q_latch = d;

  always_ff @(posedge clk) if (strobe) q_reg <= d;

endmodule
