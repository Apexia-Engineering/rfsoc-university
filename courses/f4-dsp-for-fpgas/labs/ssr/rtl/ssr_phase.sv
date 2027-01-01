// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// ssr_phase: the phase accumulator of an NCO that makes L samples per clock. Latency 2.
// RFSoC University, F4 module 10.
//
// Lane k of a word holds phase (n L + k) inc. Lane 0 is the oldest and sits in the lowest bits.

module ssr_phase #(
    parameter int L = 8
) (
    input  logic            clk,
    input  logic            rst,
    input  logic            in_valid,
    input  logic [31:0]     phase_inc,    // per sample, not per clock; hold it steady
    output logic            out_valid,
    output logic [L*32-1:0] phase
);
    logic [31:0] acc;                     // phase of lane 0
    logic [31:0] word_phase;
    logic [31:0] offset [0:L-1];          // k * phase_inc
    logic        v;

    always_ff @(posedge clk) begin
        v         <= in_valid;
        out_valid <= v;
        if (in_valid) begin
            word_phase <= acc;
            acc        <= acc + phase_inc;       // TODO: how far does the phase move in one word?
        end
        for (int k = 0; k < L; k++) begin
            offset[k]          <= '0;            // TODO: how far ahead of lane 0 is lane k?
            phase[k*32 +: 32]  <= word_phase + offset[k];
        end
        if (rst) begin
            acc       <= '0;
            v         <= 1'b0;
            out_valid <= 1'b0;
        end
    end
endmodule
