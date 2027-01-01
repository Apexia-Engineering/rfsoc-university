// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// channelizer: M complex samples in, one sample of each of M channels out, every clock. Latency 18 for M = 16.
// RFSoC University, 230 module 2.

module channelizer #(
    parameter int M = 16
) (
    input  logic            clk,
    input  logic            rst,
    input  logic            in_valid,
    input  logic [M*16-1:0] xi,               // oldest sample in lane 0
    input  logic [M*16-1:0] xq,
    output logic            out_valid,
    output logic [M*16-1:0] yi,               // channel k in lane k; channel M-1 is the one just below DC
    output logic [M*16-1:0] yq
);
    localparam int W = 18;
    localparam int BITS = $clog2(M);

    logic           fir_valid, fft_valid;
    logic [M*W-1:0] vi, vq, bi, bq;

    pfb_fir #(.M(M), .W(W)) u_fir (.clk, .rst, .in_valid, .xi, .xq, .out_valid(fir_valid), .vi, .vq);
    fft_par #(.M(M), .W(W)) u_fft (.clk, .rst, .in_valid(fir_valid), .xi(vi), .xq(vq), .out_valid(fft_valid), .yi(bi), .yq(bq));

    function automatic int where(input int k);   // the FFT lane that carries bin k
        where = 0;
        for (int b = 0; b < BITS; b++) where = where | (((k >> b) & 1) << (BITS - 1 - b));
    endfunction

    function automatic logic [15:0] sat16(input logic signed [W-1:0] v);
        if (v > 32767)       sat16 = 16'h7fff;
        else if (v < -32768) sat16 = 16'h8000;
        else                 sat16 = v[15:0];
    endfunction

    for (genvar k = 0; k < M; k++) begin : g_channel
        localparam int LANE = k;              // YOUR TURN: which FFT lane carries channel k? where() is above
        always_ff @(posedge clk) begin
            yi[k*16 +: 16] <= sat16(bi[LANE*W +: W]);
            yq[k*16 +: 16] <= sat16(bq[LANE*W +: W]);
        end
    end
    always_ff @(posedge clk) out_valid <= rst ? 1'b0 : fft_valid;
endmodule
