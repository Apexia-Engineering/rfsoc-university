// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fir_decim2: a 31-tap symmetric FIR that keeps every second output, with one multiplier. One rail.
// RFSoC University, F4 module 11.
//
// 16 different coefficients, and 16 clocks between outputs: the multiplier is busy every clock.
// Latency is 21 clocks, from the second sample of a pair to the output it completes.
//
// Hold rst high for at least 32 clocks: reset clears the sample memory one word at a time.

module fir_decim2 #(
    parameter COEF_FILE = "../mem/fir_coefs.mem"  // path from tests/, where the simulator runs
) (
    input  logic               clk,
    input  logic               rst,
    input  logic               in_valid,
    input  logic signed [17:0] x,         // Q1.17
    output logic               out_valid,
    output logic signed [15:0] y          // Q1.15
);
    localparam logic signed [47:0] HALF = 48'sd1 <<< 18;  // half of the last bit kept: shift is 19

    logic signed [17:0] coef [0:15];      // taps 0 to 15; taps 16 to 30 are the same numbers
    initial $readmemh(COEF_FILE, coef);

    // The last 32 samples. New ones arrive while the filter still works on old ones, so they go to
    // a ring: writing never moves a sample that is waiting to be read.
    logic signed [17:0] ring [0:31];
    initial for (int k = 0; k < 32; k++) ring[k] = '0;
    logic [4:0] wr, newest;
    logic       second, busy;
    logic [3:0] n;                        // which coefficient

    logic signed [17:0] early, late, c1, c2;
    logic signed [18:0] pair;
    logic signed [36:0] prod;
    logic signed [47:0] acc;
    logic [3:0] v;                        // valid and "first product" travel with the data
    logic [3:1] first;

    always_ff @(posedge clk) begin
        if (rst || in_valid) begin
            ring[wr] <= rst ? '0 : x;
            wr       <= wr + 1'b1;
        end
        // control: start after the second sample of each pair
        if (in_valid) second <= ~second;
        if (in_valid && second) begin
            newest <= wr;
            n      <= '0;
            busy   <= 1'b1;
        end else if (n == 4'd15) begin
            busy <= 1'b0;
        end else begin
            n <= n + 1'b1;
        end
        // clock 1: tap n and its mirror, tap 30 - n. Tap 15 is the middle and has no mirror.
        early <= ring[newest - 5'(n)];
        late  <= '0;                      // TODO: the mirror sample, or 0 for the middle tap
        c1    <= coef[n];
        // clock 2: pre-adder
        pair  <= '0;                      // TODO
        c2    <= c1;
        // clock 3: product
        prod  <= '0;                      // TODO
        // clock 4: accumulate. The first product starts a new sum, with the rounding half in it.
        acc   <= '0;                      // TODO: use first[3], and put HALF in here
        first <= {first[2:1], busy && n == 4'd0};
        v     <= {v[2:0], busy && n == 4'd15};
        // clock 5: drop 19 bits, saturate to 16
        out_valid <= v[3];
        y         <= '0;                  // TODO: shift by 19, and hold at the ends of 16 bits
        if (rst) begin
            second    <= 1'b0;
            busy      <= 1'b0;
            n         <= 4'd15;
            v         <= '0;
            out_valid <= 1'b0;
        end
    end
    initial wr = '0;
endmodule
