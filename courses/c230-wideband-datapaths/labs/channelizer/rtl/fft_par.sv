// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fft_par: a fully parallel M-point FFT. M samples in and M bins out, every clock. Latency 3 log2(M).
// RFSoC University, 230 module 2.
//
// Radix-2, decimation in frequency. Every stage divides by 2, so a full-scale tone can never overflow.
// The bins leave in bit-reversed order: bin k is on lane bitreverse(k). Here that is only wiring.

module fft_par #(
    parameter int M = 16,
    parameter int W = 18,
    parameter TWIDDLE_FILE = "../mem/twiddles.mem"   // {-sin, cos}, 16 bits each, M/2 of them
) (
    input  logic           clk,
    input  logic           rst,
    input  logic           in_valid,
    input  logic [M*W-1:0] xi,
    input  logic [M*W-1:0] xq,
    output logic           out_valid,
    output logic [M*W-1:0] yi,                       // bit-reversed order
    output logic [M*W-1:0] yq
);
    localparam int STAGES = $clog2(M);
    localparam int P = W + 18;                       // sum (W+1) times twiddle (16), two of them added
    localparam logic signed [P-1:0] TOP = (P'(1) <<< (W - 1)) - P'(1);

    function automatic logic signed [W-1:0] fit(input logic signed [P-1:0] v, input int bits);
        logic signed [P-1:0] r;
        r = (v + (P'(1) <<< (bits - 1))) >>> bits;   // round
        if (r > TOP)           fit = TOP[W-1:0];     // then saturate
        else if (r < -TOP - 1) fit = ~TOP[W-1:0];
        else                   fit = r[W-1:0];
    endfunction

    logic [31:0] tw [0:M/2-1];
    initial $readmemh(TWIDDLE_FILE, tw);

    logic [3*STAGES-1:0] v;
    always_ff @(posedge clk) v <= rst ? '0 : {v[3*STAGES-2:0], in_valid};
    assign out_valid = v[3*STAGES-1];

    logic signed [W-1:0] i [0:STAGES][0:M-1];
    logic signed [W-1:0] q [0:STAGES][0:M-1];

    for (genvar m = 0; m < M; m++) begin : g_io
        assign i[0][m] = xi[m*W +: W];
        assign q[0][m] = xq[m*W +: W];
        assign yi[m*W +: W] = i[STAGES][m];
        assign yq[m*W +: W] = q[STAGES][m];
    end

    for (genvar s = 0; s < STAGES; s++) begin : g_stage
        localparam int SIZE = M >> s;                // this stage works on groups of SIZE
        for (genvar b = 0; b < M / 2; b++) begin : g_bfly
            localparam int J = b % (SIZE / 2);       // place in the group
            localparam int A = (b / (SIZE / 2)) * SIZE + J;
            localparam int B = A + SIZE / 2;
            logic signed [15:0] wr, wi;
            logic signed [W:0]  si, sq, di, dq, si2, sq2;
            logic signed [P-1:0] pi, pq;
            logic signed [W-1:0] ai, aq, bi, bq;
            assign i[s+1][A] = ai;
            assign q[s+1][A] = aq;
            assign i[s+1][B] = bi;
            assign q[s+1][B] = bq;
            assign wr = tw[J << s][15:0];
            assign wi = tw[J << s][31:16];
            always_ff @(posedge clk) begin
                si  <= (W+1)'(i[s][A]) + (W+1)'(i[s][B]);           // clock 1: sum and difference
                sq  <= (W+1)'(q[s][A]) + (W+1)'(q[s][B]);
                di  <= (W+1)'(i[s][A]) - (W+1)'(i[s][B]);
                dq  <= (W+1)'(q[s][A]) - (W+1)'(q[s][B]);
                si2 <= si;                                          // clock 2: twiddle
                sq2 <= sq;
                pi  <= P'(di) * P'(wr) - P'(dq) * P'(wi);
                pq  <= P'(di) * P'(wi) + P'(dq) * P'(wr);
                ai  <= fit(P'(si2), 1);                             // clock 3: halve, round, saturate
                aq  <= fit(P'(sq2), 1);
                bi  <= fit(pi, 16);
                bq  <= fit(pq, 16);
            end
        end
    end
endmodule
