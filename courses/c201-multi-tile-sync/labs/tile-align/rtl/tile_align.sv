// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Measure and correct TILES streams against one PL SYSREF. Software reads count and lane,
// works out the delays and writes them to amount: the same split as the real thing.

module tile_align #(
    parameter int TILES  = 4,
    parameter int LANES  = 8,
    parameter int SAMP_W = 16
) (
    input  logic                          clk,
    input  logic                          rst,
    input  logic                          sysref_rise,
    input  logic [TILES*LANES*SAMP_W-1:0] din,
    input  logic [TILES*LANES-1:0]        marker,
    input  logic [TILES*5-1:0]            amount,
    output logic [TILES*8-1:0]            count,
    output logic [TILES*4-1:0]            lane,
    output logic [TILES-1:0]              done,
    output logic [TILES*LANES*SAMP_W-1:0] dout
);

    localparam int WORD_W = LANES * SAMP_W;

    for (genvar t = 0; t < TILES; t++) begin : g_tile
        marker_meter #(
            .LANES(LANES)
        ) meter (
            .clk        (clk),
            .rst        (rst),
            .sysref_rise(sysref_rise),
            .marker     (marker[t*LANES+:LANES]),
            .count      (count[t*8+:8]),
            .lane       (lane[t*4+:4]),
            .done       (done[t])
        );

        sample_delay #(
            .LANES (LANES),
            .SAMP_W(SAMP_W)
        ) delay (
            .clk   (clk),
            .amount(amount[t*5+:5]),
            .din   (din[t*WORD_W+:WORD_W]),
            .dout  (dout[t*WORD_W+:WORD_W])
        );
    end

endmodule
