// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// ssr_fir: a 32-tap symmetric FIR that takes L samples and gives L samples every clock. Latency 6.
// RFSoC University, 230 module 1.
//
// Lane k of a word holds sample n L + k. Lane 0 is the oldest and sits in the lowest bits.
// The taps are symmetric, so each output adds two samples first and needs 16 products, not 32.

module ssr_fir #(
    parameter int L = 8,
    parameter COEF_FILE = "../mem/coefs.mem"  // path from tests/, where the simulator runs
) (
    input  logic            clk,
    input  logic            rst,
    input  logic            in_valid,
    input  logic [L*16-1:0] x,                // L samples, Q1.15
    output logic            out_valid,
    output logic [L*16-1:0] y
);
    localparam int TAPS = 32;
    localparam int HALF = TAPS / 2;
    localparam logic signed [37:0] ROUND = 38'sd1 <<< 14;

    logic signed [15:0] coef [0:TAPS-1];      // the second half repeats the first and is not used
    initial $readmemh(COEF_FILE, coef);

    // window[TAPS-1+k] is lane k of the newest word; lower indices are older samples.
    logic signed [15:0] window [0:TAPS+L-2];
    logic [4:0]         v;

    always_ff @(posedge clk) begin
        v         <= {v[3:0], in_valid};
        out_valid <= v[4];
        if (in_valid) begin                   // clock 1: slide by a whole word
            for (int j = 0; j < TAPS - 1; j++) window[j] <= window[j+L];
            for (int k = 0; k < L; k++)        window[TAPS-1+k] <= x[k*16 +: 16];
        end
        if (rst) begin
            v         <= '0;
            out_valid <= 1'b0;
            for (int j = 0; j < TAPS + L - 1; j++) window[j] <= '0;
        end
    end

    for (genvar k = 0; k < L; k++) begin : g_lane
        localparam int NEWEST = TAPS - 1;     // YOUR TURN: which entry holds the newest sample of lane k?
        logic signed [16:0] pair [0:HALF-1];
        logic signed [32:0] prod [0:HALF-1];
        logic signed [34:0] part [0:3];
        logic signed [37:0] sum, rounded;
        assign rounded = (sum + ROUND) >>> 15;
        always_ff @(posedge clk) begin
            for (int i = 0; i < HALF; i++) begin
                pair[i] <= 17'(window[NEWEST-i]) + 17'(window[NEWEST-(TAPS-1-i)]);   // clock 2
                prod[i] <= coef[i] * pair[i];                                        // clock 3
            end
            for (int j = 0; j < 4; j++)                                              // clock 4
                part[j] <= 35'(prod[4*j]) + 35'(prod[4*j+1]) + 35'(prod[4*j+2]) + 35'(prod[4*j+3]);
            sum <= 38'(part[0]) + 38'(part[1]) + 38'(part[2]) + 38'(part[3]);        // clock 5
            if (rounded > 38'sd32767)       y[k*16 +: 16] <= 16'h7fff;               // clock 6
            else if (rounded < -38'sd32768) y[k*16 +: 16] <= 16'h8000;
            else                            y[k*16 +: 16] <= 16'(rounded);
        end
    end
endmodule
