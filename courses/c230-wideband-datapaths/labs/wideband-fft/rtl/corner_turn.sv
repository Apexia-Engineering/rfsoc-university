// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// corner_turn: puts the bins of an L-lane FFT back in order, without ever stopping. RFSoC University, 230 module 3.
//
// In, at clock k of a frame:   lane q holds bin k + q M.         (M = N / L)
// Out, at clock t of a frame:  lane q holds bin t L + q.
//
// Two copies of the memory: one fills while the other empties. Each copy is L banks of M words with one
// write port and one read port, so the L bins that arrive together, and the L bins that leave together,
// must all sit in different banks. L has to divide M. A frame leaves M + 2 clocks after it entered.

module corner_turn #(
    parameter int L = 4,
    parameter int M = 8,
    parameter int W = 32
) (
    input  logic           clk,
    input  logic           rst,
    input  logic           in_valid,      // frames back to back or with gaps; the first word after reset is clock 0
    input  logic [L*W-1:0] d,
    output logic           out_valid,
    output logic           out_first,     // high with bins 0 to L-1
    output logic [L*W-1:0] q
);
    localparam int LB = $clog2(L);
    localparam int MB = $clog2(M);
    localparam logic [MB-1:0] LAST = MB'(M - 1);

    logic [MB-1:0] wk, rt;                // write clock and read clock inside a frame
    logic          wside, rside;          // which copy each side uses
    logic          reading, rvalid, rfirst;
    logic [LB-1:0] rrot;

    always_ff @(posedge clk) begin
        if (in_valid) begin
            wk <= wk + 1'b1;
            if (wk == LAST) wside <= ~wside;
        end
        if (reading) rt <= rt + 1'b1;
        if (in_valid && wk == LAST) begin // a copy is full: read it, starting on the next clock
            reading <= 1'b1;
            rside   <= wside;
        end else if (rt == LAST) begin
            reading <= 1'b0;
        end
        rvalid    <= reading;
        rfirst    <= reading && (rt == '0);
        rrot      <= LB'(rt >> (MB - LB));
        out_valid <= rvalid;
        out_first <= rfirst;
        if (rst) begin
            wk        <= '0;
            rt        <= '0;
            wside     <= 1'b0;
            reading   <= 1'b0;
            rvalid    <= 1'b0;
            out_valid <= 1'b0;
        end
    end

    // Bin b lives in bank (b + b / M) mod L, at address b / L.
    //   Writing: bins k + q M are in banks k + q, at addresses (k + q M) / L.
    //   Reading: bins t L + q are in banks q + t L / M, all at address t.
    logic [L*W-1:0] bank_out;
    for (genvar s = 0; s < L; s++) begin : g_bank
        logic [W-1:0]  mem [0:2*M-1];
        logic [LB-1:0] lane;
        logic [MB-1:0] waddr;
        logic [W-1:0]  rd;
        assign lane  = LB'(s);            // YOUR TURN: which lane writes bank s at write clock wk?
        assign waddr = MB'({lane, wk} >> LB);
        always_ff @(posedge clk) begin
            if (in_valid) mem[{wside, waddr}] <= d[lane*W +: W];
            rd <= mem[{rside, rt}];
        end
        assign bank_out[s*W +: W] = rd;
    end

    for (genvar o = 0; o < L; o++) begin : g_out
        logic [LB-1:0] from;
        assign from = LB'(o);             // YOUR TURN: which bank holds the bin for lane o?
        always_ff @(posedge clk) q[o*W +: W] <= bank_out[from*W +: W];
    end
endmodule
