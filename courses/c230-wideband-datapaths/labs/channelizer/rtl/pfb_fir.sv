// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// pfb_fir: the filter half of a channelizer. M branches of T taps, M complex samples per clock. Latency 5.
// RFSoC University, 230 module 2.
//
// Lane m feeds branch m and no other, so each branch is a short FIR that runs at the clock rate.

module pfb_fir #(
    parameter int M = 16,
    parameter int T = 8,                      // a multiple of 4, for the adder tree
    parameter int W = 18,                     // output width: two guard bits over the input's 16
    parameter COEF_FILE = "../mem/coefs.mem"  // path from tests/, where the simulator runs
) (
    input  logic            clk,
    input  logic            rst,
    input  logic            in_valid,
    input  logic [M*16-1:0] xi,               // M samples, oldest in lane 0
    input  logic [M*16-1:0] xq,
    output logic            out_valid,
    output logic [M*W-1:0]  vi,
    output logic [M*W-1:0]  vq
);
    localparam logic signed [37:0] TOP = (38'sd1 <<< (W - 1)) - 38'sd1;

    logic signed [15:0] coef [0:M*T-1];       // the prototype, in order: coef[0] meets the oldest sample
    initial $readmemh(COEF_FILE, coef);

    logic [3:0] v;
    always_ff @(posedge clk) begin
        v         <= rst ? '0 : {v[2:0], in_valid};
        out_valid <= rst ? 1'b0 : v[3];
    end

    logic [2*M*16-1:0] x_all;                 // I of every lane, then Q: both parts get the same hardware
    logic [2*M*W-1:0]  v_all;
    assign x_all    = {xq, xi};
    assign {vq, vi} = v_all;

    for (genvar m = 0; m < M; m++) begin : g_branch
        for (genvar c = 0; c < 2; c++) begin : g_iq
            logic signed [15:0] x, line [0:T-1];     // line[0] is this clock's sample, line[T-1] is T-1 frames old
            logic signed [31:0] prod [0:T-1];
            logic signed [33:0] part [0:T/4-1];
            logic signed [37:0] acc, sum, rounded;
            logic signed [W-1:0] y;
            assign x       = x_all[(c*M + m)*16 +: 16];
            assign v_all[(c*M + m)*W +: W] = y;
            assign rounded = (sum + 38'sd16384) >>> 15;
            always_comb begin
                acc = '0;
                for (int j = 0; j < T / 4; j++) acc = acc + 38'(part[j]);
            end
            always_ff @(posedge clk) begin
                if (in_valid) begin                                            // clock 1
                    line[0] <= x;
                    for (int r = 1; r < T; r++) line[r] <= line[r-1];
                end
                if (rst) for (int r = 0; r < T; r++) line[r] <= '0;
                for (int r = 0; r < T; r++)                                    // clock 2
                    prod[r] <= line[T-1-r] * coef[m*T + r];          // YOUR TURN: this is the wrong coefficient. Which one does tap r of branch m need?
                for (int j = 0; j < T / 4; j++)                                // clock 3
                    part[j] <= 34'(prod[4*j]) + 34'(prod[4*j+1]) + 34'(prod[4*j+2]) + 34'(prod[4*j+3]);
                sum <= acc;                                                    // clock 4
                if (rounded > TOP)             y <= TOP[W-1:0];                // clock 5
                else if (rounded < -TOP - 1)   y <= ~TOP[W-1:0];
                else                           y <= rounded[W-1:0];
            end
        end
    end
endmodule
