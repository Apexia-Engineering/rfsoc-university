// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A skid buffer: one pipeline stage for an AXI4-Stream, in both directions.
// Every output, s_axis_tready included, must come straight from a flip-flop.
//
// This version has the registers but not the skid slot. It compiles, it looks
// right in a quick test, and it loses a beat every time the output stalls.
module axis_skid #(
    parameter int WIDTH = 32
) (
    input  logic             aclk,
    input  logic             aresetn,
    input  logic [WIDTH-1:0] s_axis_tdata,
    input  logic             s_axis_tlast,
    input  logic             s_axis_tvalid,
    output logic             s_axis_tready,
    output logic [WIDTH-1:0] m_axis_tdata,
    output logic             m_axis_tlast,
    output logic             m_axis_tvalid,
    input  logic             m_axis_tready
);
    logic out_free;

    assign out_free = !m_axis_tvalid || m_axis_tready;   // the output register can take a beat

    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            m_axis_tvalid <= 1'b0;
            s_axis_tready <= 1'b0;
        end else begin
            // Your code: add a skid slot (data, last and a full flag). If a beat is taken while
            // the output register is busy, put it there and drop s_axis_tready. When the output
            // is free again, the waiting beat goes first.
            s_axis_tready <= out_free;
            if (out_free) begin
                m_axis_tdata  <= s_axis_tdata;
                m_axis_tlast  <= s_axis_tlast;
                m_axis_tvalid <= s_axis_tvalid && s_axis_tready;
            end
        end
    end
endmodule
