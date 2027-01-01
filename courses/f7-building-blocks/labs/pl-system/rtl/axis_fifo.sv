// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A small stream FIFO for a source that cannot wait. When it is full, the beat is
// dropped, and `dropped` is high for one clock to say so.
module axis_fifo #(
    parameter int WIDTH      = 64,
    parameter int DEPTH_LOG2 = 6
) (
    input  logic             aclk,
    input  logic             aresetn,
    input  logic [WIDTH-1:0] s_axis_tdata,
    input  logic             s_axis_tvalid,
    output logic             dropped,
    output logic [WIDTH-1:0] m_axis_tdata,
    output logic             m_axis_tvalid,
    input  logic             m_axis_tready
);
    logic [WIDTH-1:0]      mem [0:2**DEPTH_LOG2-1];
    logic [DEPTH_LOG2-1:0] wr, rd;
    logic [DEPTH_LOG2:0]   count;
    logic                  push, pop, full;

    assign full          = count[DEPTH_LOG2];
    assign push          = s_axis_tvalid && !full;
    assign pop           = m_axis_tvalid && m_axis_tready;
    assign m_axis_tvalid = count != 0;
    assign m_axis_tdata  = mem[rd];

    always_ff @(posedge aclk) begin
        if (push) mem[wr] <= s_axis_tdata;
        if (!aresetn) begin
            wr      <= '0;
            rd      <= '0;
            count   <= '0;
            dropped <= 1'b0;
        end else begin
            if (push) wr <= wr + 1'b1;
            if (pop)  rd <= rd + 1'b1;
            count   <= count + (DEPTH_LOG2+1)'(push) - (DEPTH_LOG2+1)'(pop);
            dropped <= s_axis_tvalid && full;
        end
    end
endmodule
