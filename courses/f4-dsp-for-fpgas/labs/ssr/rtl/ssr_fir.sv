// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// ssr_fir: a 16-tap FIR that takes L samples and gives L samples every clock. Latency 5.
// RFSoC University, F4 module 10.
//
// Lane k of a word holds sample n L + k. Lane 0 is the oldest and sits in the lowest bits.
// 16 L multipliers: every output needs its own 16 products, and there are L outputs per clock.

module ssr_fir #(
    parameter int L = 8,
    parameter COEF_FILE = "../coefs.mem"  // path from tests/, where the simulator runs
) (
    input  logic            clk,
    input  logic            rst,
    input  logic            in_valid,
    input  logic [L*16-1:0] x,            // L samples, Q1.15
    output logic            out_valid,
    output logic [L*16-1:0] y
);
    localparam int TAPS = 16;
    localparam int SHIFT = 15;            // coefficients are Q1.15
    localparam logic signed [35:0] HALF = 36'sd1 <<< (SHIFT - 1);

    logic signed [15:0] coef [0:TAPS-1];
    initial $readmemh(COEF_FILE, coef);

    // window[0] is the oldest sample any lane needs, window[TAPS-1+k] is lane k of the newest word.
    logic signed [15:0] window [0:TAPS+L-2];
    logic [3:0]         v;

    always_ff @(posedge clk) begin
        v         <= {v[2:0], in_valid};
        out_valid <= v[3];
        if (in_valid) begin               // clock 1: slide by a whole word
            // TODO: move window[0] to window[TAPS-2] on by one word, then put the L new samples,
            // lane 0 first, into window[TAPS-1] and up.
            for (int j = 0; j < TAPS + L - 1; j++) window[j] <= '0;
        end
        if (rst) begin
            v         <= '0;
            out_valid <= 1'b0;
            for (int j = 0; j < TAPS + L - 1; j++) window[j] <= '0;
        end
    end

    for (genvar k = 0; k < L; k++) begin : g_lane
        logic signed [31:0] prod [0:TAPS-1];
        logic signed [33:0] part [0:3];
        logic signed [35:0] sum, rounded;
        assign rounded = (sum + HALF) >>> SHIFT;
        always_ff @(posedge clk) begin
            for (int i = 0; i < TAPS; i++)                    // clock 2: y[nL+k] needs x[nL+k-i]
                prod[i] <= coef[i] * window[0];               // TODO: which entry of window is that?
            for (int j = 0; j < 4; j++)                       // clock 3: four sums of four
                part[j] <= 34'(prod[4*j]) + 34'(prod[4*j+1]) + 34'(prod[4*j+2]) + 34'(prod[4*j+3]);
            sum <= 36'(part[0]) + 36'(part[1]) + 36'(part[2]) + 36'(part[3]);    // clock 4
            if (rounded > 36'sd32767)       y[k*16 +: 16] <= 16'h7fff;           // clock 5
            else if (rounded < -36'sd32768) y[k*16 +: 16] <= 16'h8000;
            else                            y[k*16 +: 16] <= 16'(rounded);
        end
    end
endmodule
