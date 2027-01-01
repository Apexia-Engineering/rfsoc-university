// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// mixer: a real sample times (cosine - j sine), rounded from 32 fraction bits to 17. Latency 3.
// RFSoC University, F4 module 11.

module mixer (
    input  logic               clk,
    input  logic               rst,
    input  logic               in_valid,
    input  logic signed [15:0] x,         // Q1.15
    input  logic signed [17:0] cosine,    // Q1.17
    input  logic signed [17:0] sine,
    output logic               out_valid,
    output logic signed [17:0] i,         // Q1.17
    output logic signed [17:0] q
);
    localparam logic signed [34:0] HALF = 35'sd1 <<< 14;  // half of the new last bit

    logic signed [15:0] x_r;
    logic signed [17:0] cos_r, sin_r;
    logic signed [33:0] p_cos, p_sin;
    logic signed [34:0] sum_i, sum_q;
    logic [2:0] v;

    // Neither sum can need more than 18 bits after the shift: |x| <= 2^15 and |cosine| < 2^17.
    assign sum_i = HALF + 35'(p_cos);
    assign sum_q = HALF - 35'(p_sin);

    always_ff @(posedge clk) begin
        v     <= {v[1:0], in_valid};
        x_r   <= x;                       // clock 1
        cos_r <= cosine;
        sin_r <= sine;
        p_cos <= x_r * cos_r;             // clock 2
        p_sin <= x_r * sin_r;
        i     <= 18'(sum_i >>> 15);       // clock 3
        q     <= 18'(sum_q >>> 15);
        if (rst) v <= '0;
    end

    assign out_valid = v[2];
endmodule
