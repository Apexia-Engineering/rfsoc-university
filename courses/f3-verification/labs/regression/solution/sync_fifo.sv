// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// sync_fifo: a first-in, first-out buffer with one clock. RFSoC University, F3 module 7.
//
//   wr = 1 and full = 0    din is stored at the back
//   rd = 1 and empty = 0   the front word leaves, and dout shows the next one
//   dout always shows the front word while empty = 0
//   A write while full is 1, or a read while empty is 1, does nothing at all.
//
// Reference answer: a full FIFO refuses a write, even when a word leaves on the same clock.
module sync_fifo #(
    parameter int DEPTH = 16,             // a power of two
    parameter int WIDTH = 8
) (
    input  logic             clk,
    input  logic             rst,         // synchronous, active high
    input  logic             wr,
    input  logic [WIDTH-1:0] din,
    input  logic             rd,
    output logic [WIDTH-1:0] dout,
    output logic             full,
    output logic             empty
);
    localparam int AW = $clog2(DEPTH);

    logic [WIDTH-1:0] mem [DEPTH];
    logic [AW-1:0]    wp, rp;
    logic [AW:0]      count;
    logic             put, get;

    assign full  = count == (AW+1)'(DEPTH);
    assign empty = count == '0;
    assign dout  = mem[rp];
    assign get   = rd && !empty;
    assign put   = wr && !full;

    always_ff @(posedge clk) begin
        if (put) begin
            mem[wp] <= din;
        end
        if (rst) begin
            wp    <= '0;
            rp    <= '0;
            count <= '0;
        end else begin
            wp    <= wp + AW'(put);
            rp    <= rp + AW'(get);
            count <= count + (AW+1)'(put) - (AW+1)'(get);
        end
    end
endmodule
