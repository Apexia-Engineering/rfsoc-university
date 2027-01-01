// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// ddc: real 307.2 MSPS in, complex 19.2 MSPS out, tuned by phase_inc.
// RFSoC University, F4 module 11. This file is given: the work is in the blocks.
//
// Hold rst high for at least 32 clocks (see fir_decim2).

module ddc (
    input  logic               clk,
    input  logic               rst,
    input  logic        [31:0] phase_inc, // f / 307.2 MHz * 2^32
    input  logic               in_valid,
    input  logic signed [15:0] x,         // Q1.15
    output logic               out_valid,
    output logic signed [15:0] i,         // Q1.15
    output logic signed [15:0] q
);
    logic               nco_valid, mix_valid, cic_valid;
    logic               cic_valid_q, fir_valid_i, fir_valid_q;  // the rails run in step
    logic signed [17:0] cosine, sine, mix_i, mix_q, cic_i, cic_q;
    logic signed [15:0] x_d [0:2];        // wait for the NCO, which takes 3 clocks

    always_ff @(posedge clk) begin
        x_d[0] <= x;
        x_d[1] <= x_d[0];
        x_d[2] <= x_d[1];
    end

    nco u_nco (.clk, .rst, .in_valid, .phase_inc, .out_valid(nco_valid), .cosine, .sine);

    mixer u_mixer (.clk, .rst, .in_valid(nco_valid), .x(x_d[2]), .cosine, .sine,
                   .out_valid(mix_valid), .i(mix_i), .q(mix_q));

    cic_decim u_cic_i (.clk, .rst, .in_valid(mix_valid), .x(mix_i), .out_valid(cic_valid),   .y(cic_i));
    cic_decim u_cic_q (.clk, .rst, .in_valid(mix_valid), .x(mix_q), .out_valid(cic_valid_q), .y(cic_q));

    fir_decim2 u_fir_i (.clk, .rst, .in_valid(cic_valid),   .x(cic_i), .out_valid(fir_valid_i), .y(i));
    fir_decim2 u_fir_q (.clk, .rst, .in_valid(cic_valid_q), .x(cic_q), .out_valid(fir_valid_q), .y(q));

    assign out_valid = fir_valid_i && fir_valid_q;
endmodule
