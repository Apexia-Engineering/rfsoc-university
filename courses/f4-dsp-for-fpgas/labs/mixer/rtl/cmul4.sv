// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// cmul4: (ai + j aq)(bi + j bq) with four multipliers, full precision, latency 3.
// RFSoC University, F4 module 7.

module cmul4 #(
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
    localparam int M_W = A_W + B_W;      // one full product
    localparam int P_W = M_W + 1;        // the sum of two

    logic signed [A_W-1:0] ai_r, aq_r;
    logic signed [B_W-1:0] bi_r, bq_r;
    logic signed [M_W-1:0] m_ii, m_qq, m_iq, m_qi;
    logic [2:0] v = '0;

    always_ff @(posedge clk) begin
        v    <= {v[1:0], in_valid};
        ai_r <= ai;                      // clock 1: input registers
        aq_r <= aq;
        bi_r <= bi;
        bq_r <= bq;
        m_ii <= ai_r * bi_r;             // clock 2: products
        m_qq <= aq_r * bq_r;
        m_iq <= ai_r * bq_r;
        m_qi <= aq_r * bi_r;
        pi   <= P_W'(m_ii) - P_W'(m_qq); // clock 3: sums, one bit wider
        pq   <= P_W'(m_iq) + P_W'(m_qi);
    end

    assign out_valid = v[2];
endmodule
