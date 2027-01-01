// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// axis_fifo: a queue of DEPTH beats between two AXI4-Streams. RFSoC University, F3 module 8.
//
//   1. Beats come out in the order they went in, each with its own tlast. None is lost or repeated.
//   2. It holds exactly DEPTH beats: with the output stalled, it takes DEPTH beats and then
//      s_tready goes low.
//   3. level is the number of beats inside.
//   4. Both sides follow the AXI4-Stream rules.
//   5. With nobody waiting, a beat goes in and a beat comes out on every clock.
//   6. A reset empties it, at any time.
module axis_fifo #(
    parameter int DEPTH = 16,             // a power of two
    parameter int WIDTH = 16
) (
    input  logic                     clk,
    input  logic                     rst,   // synchronous, active high
    input  logic [WIDTH-1:0]         s_tdata,
    input  logic                     s_tlast,
    input  logic                     s_tvalid,
    output logic                     s_tready,
    output logic [WIDTH-1:0]         m_tdata,
    output logic                     m_tlast,
    output logic                     m_tvalid,
    input  logic                     m_tready,
    output logic [$clog2(DEPTH):0]   level
);
    localparam int AW = $clog2(DEPTH);

    logic [WIDTH:0]  mem [DEPTH];         // {tlast, tdata}
    logic [AW-1:0]   wp, rp;              // where the next beat goes, where the oldest one is
    logic            put, get;

    assign s_tready = level != (AW+1)'(DEPTH);
    assign m_tvalid = level != '0;
    assign put      = s_tvalid && s_tready;
    assign get      = m_tvalid && m_tready;
    assign {m_tlast, m_tdata} = mem[rp];

    always_ff @(posedge clk) begin
        if (put) begin
            mem[wp] <= {s_tlast, s_tdata};
        end
        if (rst) begin
            wp    <= '0;
            rp    <= '0;
            level <= '0;
        end else begin
            if (put) begin
                wp <= wp + 1'b1;
            end
            if (get) begin
                rp <= rp + 1'b1;
            end
            if (put && !get) begin
                level <= level + 1'b1;
            end else if (get && !put) begin
                level <= level - 1'b1;
            end
        end
    end
endmodule
