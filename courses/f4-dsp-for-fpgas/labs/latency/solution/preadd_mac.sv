// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// preadd_mac: y = (a + b) * c + d, one result per clock, latency 4.
// RFSoC University, F4 module 9.
//
// The four registers are where a DSP48E2 has them: inputs, pre-adder, multiplier, output adder.
// a, b, c and d of one sample arrive on the same clock, and their result leaves on one clock.

module preadd_mac (
    input  logic               clk,
    input  logic               in_valid,
    input  logic signed [17:0] a,
    input  logic signed [17:0] b,
    input  logic signed [17:0] c,
    input  logic signed [36:0] d,
    output logic               out_valid,
    output logic signed [37:0] y
);
    logic signed [17:0] a1, b1, c1, c2;
    logic signed [36:0] d1, d2, d3;
    logic signed [18:0] sum;
    logic signed [36:0] prod;
    logic [3:0]         v = '0;

    always_ff @(posedge clk) begin
        v    <= {v[2:0], in_valid};
        a1   <= a;                        // clock 1
        b1   <= b;
        c1   <= c;
        d1   <= d;
        sum  <= 19'(a1) + 19'(b1);        // clock 2
        c2   <= c1;
        d2   <= d1;
        prod <= sum * c2;                 // clock 3
        d3   <= d2;
        y    <= 38'(prod) + 38'(d3);      // clock 4
    end

    assign out_valid = v[3];
endmodule
