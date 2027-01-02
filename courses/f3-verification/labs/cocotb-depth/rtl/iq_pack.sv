// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// iq_pack: joins a stream of I, Q, I, Q samples into one complex word per pair.
// RFSoC University, F3 module 3.
//
//   Input: 16-bit samples, I first, then Q. Output: 32 bits, I in the low half, Q in the high half.
//   m_tlast copies the s_tlast of the Q sample. An input packet always has an even length.
//   Both sides follow the AXI4-Stream rules, and with nobody waiting the input never pauses.
module iq_pack (
    input  logic        clk,
    input  logic        rst,              // synchronous, active high
    input  logic [15:0] s_tdata,
    input  logic        s_tlast,
    input  logic        s_tvalid,
    output logic        s_tready,
    output logic [31:0] m_tdata,
    output logic        m_tlast,
    output logic        m_tvalid,
    input  logic        m_tready
);
    logic [15:0] i_held;
    logic        have_i;
    logic        full;                    // the output register holds a pair

    assign m_tvalid = full;
    assign s_tready = !have_i || !full || m_tready;

    always_ff @(posedge clk) begin
        if (rst) begin
            have_i <= 1'b0;
            full   <= 1'b0;
        end else begin
            if (m_tready) begin
                full <= 1'b0;
            end
            if (s_tvalid && s_tready && !have_i) begin
                i_held <= s_tdata;
                have_i <= 1'b1;
            end else if (s_tvalid && s_tready) begin
                m_tdata <= {s_tdata, i_held};
                m_tlast <= s_tlast;
                full    <= 1'b1;
                have_i  <= 1'b0;
            end
        end
    end

`ifdef FORMAL
    `include "iq_pack_props.svh"          // module 6 keeps its properties in a file of their own
`endif
endmodule
