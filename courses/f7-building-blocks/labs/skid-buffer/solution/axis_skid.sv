// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A skid buffer: one pipeline stage for an AXI4-Stream, in both directions.
// Every output, s_axis_tready included, comes straight from a flip-flop, and it
// still moves one beat per clock.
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
    // The skid slot holds the one beat that arrives in the clock in which the
    // output stalls, before the source can have seen tready go low.
    logic [WIDTH-1:0] skid_data;
    logic             skid_last;
    logic             skid_full;
    logic             out_free;

    assign out_free = !m_axis_tvalid || m_axis_tready;   // the output register can take a beat

    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            m_axis_tvalid <= 1'b0;
            skid_full     <= 1'b0;
            s_axis_tready <= 1'b0;
        end else begin
            if (out_free) begin
                if (skid_full) begin                     // the waiting beat goes first
                    m_axis_tdata  <= skid_data;
                    m_axis_tlast  <= skid_last;
                    m_axis_tvalid <= 1'b1;
                    skid_full     <= 1'b0;
                end else begin
                    m_axis_tdata  <= s_axis_tdata;
                    m_axis_tlast  <= s_axis_tlast;
                    m_axis_tvalid <= s_axis_tvalid && s_axis_tready;
                end
                s_axis_tready <= 1'b1;
            end else if (s_axis_tvalid && s_axis_tready) begin
                skid_data     <= s_axis_tdata;           // no room in front: step aside
                skid_last     <= s_axis_tlast;
                skid_full     <= 1'b1;
                s_axis_tready <= 1'b0;
            end
        end
    end
endmodule
