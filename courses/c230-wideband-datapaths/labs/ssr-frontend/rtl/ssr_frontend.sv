// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// ssr_frontend: NCO, mixer and two FIRs at L samples per clock. Latency 12.
// RFSoC University, 230 module 1.
//
// The samples wait 3 clocks for the NCO, and the valid bit waits 3 more for the mixer.
// Get either delay wrong and the answer is still a clean tone, with the wrong phase.

module ssr_frontend #(
    parameter int L = 8
) (
    input  logic            clk,
    input  logic            rst,
    input  logic            in_valid,
    input  logic [31:0]     phase_inc,
    input  logic [L*16-1:0] x,                // L real samples from the RF-ADC
    output logic            out_valid,
    output logic [L*16-1:0] i_o,
    output logic [L*16-1:0] q_o
);
    logic            nco_valid, q_valid;
    logic [L*16-1:0] c, s, im, qm;
    logic [L*16-1:0] xd [0:2];
    logic [2:0]      mv;

    always_ff @(posedge clk) begin
        xd[0] <= x;
        xd[1] <= xd[0];
        xd[2] <= xd[1];
        mv    <= rst ? 3'b000 : {mv[1:0], nco_valid};
    end

    ssr_nco #(.L(L)) u_nco (.clk, .rst, .in_valid, .phase_inc, .out_valid(nco_valid), .cos_o(c), .sin_o(s));
    ssr_mix #(.L(L)) u_mix (.clk, .x(xd[2]), .cos_i(c), .sin_i(s), .i_o(im), .q_o(qm));
    ssr_fir #(.L(L)) u_fir_i (.clk, .rst, .in_valid(mv[2]), .x(im), .out_valid, .y(i_o));
    ssr_fir #(.L(L)) u_fir_q (.clk, .rst, .in_valid(mv[2]), .x(qm), .out_valid(q_valid), .y(q_o));
endmodule
