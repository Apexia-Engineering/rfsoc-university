// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// cmul3: the same product as cmul4, with three multipliers, latency 4.
// RFSoC University, F4 module 7.
//
//   k1 = bi * (ai + aq)
//   k2 = ai * (bq - bi)
//   k3 = aq * (bi + bq)
//   pi = k1 - k3        pq = k1 + k2

module cmul3 #(
    parameter int A_W = 16,
    parameter int B_W = 18
) (
    input  logic                       clk,
    input  logic                       in_valid,
    input  logic signed [A_W-1:0]      ai,
    input  logic signed [A_W-1:0]      aq,
    input  logic signed [B_W-1:0]      bi,
    input  logic signed [B_W-1:0]      bq,
    output logic                       out_valid,
    output logic signed [A_W+B_W:0]    pi,
    output logic signed [A_W+B_W:0]    pq
);
    localparam int M_W = A_W + B_W + 1;  // each product has one input a bit wider
    localparam int P_W = A_W + B_W + 1;

    logic signed [A_W-1:0] ai_r, aq_r, ai_rr, aq_rr;
    logic signed [B_W-1:0] bi_r, bq_r, bi_rr;
    logic signed [A_W:0]   a_sum;        // pre-adders: one bit wider than their inputs
    logic signed [B_W:0]   b_dif, b_sum;
    logic signed [M_W-1:0] k1, k2, k3;
    logic [3:0] v = '0;

    always_ff @(posedge clk) begin
        v     <= {v[2:0], in_valid};
        ai_r  <= ai;                     // clock 1: input registers
        aq_r  <= aq;
        bi_r  <= bi;
        bq_r  <= bq;
        a_sum <= (A_W + 1)'(ai_r) + (A_W + 1)'(aq_r);  // clock 2: pre-adders
        b_dif <= (B_W + 1)'(bq_r) - (B_W + 1)'(bi_r);
        b_sum <= (B_W + 1)'(bi_r) + (B_W + 1)'(bq_r);
        ai_rr <= ai_r;                   // the other factor waits one clock too
        aq_rr <= aq_r;
        bi_rr <= bi_r;
        // TODO clock 3: the three products from the header. Every factor you need is
        // already registered above, in the clock where it belongs.
        k1    <= '0;
        k2    <= '0;
        k3    <= '0;
        // TODO clock 4: pi and pq from k1, k2 and k3.
        pi    <= '0;
        pq    <= '0;
    end

    assign out_valid = v[3];
endmodule
