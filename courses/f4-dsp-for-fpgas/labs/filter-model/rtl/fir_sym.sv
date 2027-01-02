// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fir_sym: a 65-tap symmetric FIR in transposed form, one sample per clock, latency 4.
// RFSoC University, F4 module 8. This file is given; the model is the exercise.

module fir_sym #(
    parameter int TAPS = 65,
    parameter int SHIFT = 18,
    parameter COEF_FILE = "../vectors/coefs.mem"  // path from tests/, where the simulator runs
) (
    input  logic               clk,
    input  logic               rst,
    input  logic               in_valid,
    input  logic signed [15:0] x,         // Q1.15
    output logic               out_valid,
    output logic signed [15:0] y          // Q1.15
);
    localparam int HALF_TAPS = TAPS / 2 + 1;
    // The sum of |h| is under 2^19 in the coefficient's integers, so 16 + 19 bits hold any output.
    localparam int S_W = 36;
    localparam logic signed [S_W-1:0] HALF = S_W'(1) <<< (SHIFT - 1);

    logic signed [17:0]    coef [0:HALF_TAPS-1];
    initial $readmemh(COEF_FILE, coef);

    logic signed [15:0]    x_r;
    logic signed [33:0]    prod [0:HALF_TAPS-1];   // each product feeds two taps
    logic signed [S_W-1:0] sum  [0:TAPS-1];
    logic signed [S_W-1:0] rounded;
    logic [2:0]            v;

    assign rounded = (sum[0] + HALF) >>> SHIFT;

    always_ff @(posedge clk) begin
        v <= {v[1:0], in_valid};
        if (in_valid) x_r <= x;                                     // clock 1
        out_valid <= v[2];                                          // clock 4
        if (rounded > S_W'(32767))       y <= 16'sh7fff;
        else if (rounded < -S_W'(32768)) y <= 16'sh8000;
        else                             y <= 16'(rounded);
        if (rst) begin
            v         <= '0;
            out_valid <= 1'b0;
        end
    end

    for (genvar k = 0; k < HALF_TAPS; k++) begin : g_prod           // clock 2
        always_ff @(posedge clk) if (v[0]) prod[k] <= x_r * coef[k];
    end

    for (genvar k = 0; k < TAPS; k++) begin : g_sum                 // clock 3
        localparam int P = (k < HALF_TAPS) ? k : TAPS - 1 - k;
        logic signed [S_W-1:0] carry_in;                            // the last tap has nothing before it
        if (k == TAPS - 1) begin : g_last
            assign carry_in = '0;
        end else begin : g_chain
            assign carry_in = sum[k+1];
        end
        always_ff @(posedge clk)
            if (rst)       sum[k] <= '0;
            else if (v[1]) sum[k] <= carry_in + S_W'(prod[P]);
    end
endmodule
