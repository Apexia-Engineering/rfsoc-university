// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A stand-in for an ADC. Each beat holds four 16-bit samples, oldest in the lowest
// bits, and the samples count up, so a missing one is easy to spot.
// One beat comes every gap + 1 clocks. Like a converter it has no tready: if nobody
// takes a beat, it is gone.
module sample_gen (
    input  logic        aclk,
    input  logic        enable,            // 0 also sets the count back to 0
    input  logic [7:0]  gap,
    output logic [63:0] m_axis_tdata,
    output logic        m_axis_tvalid
);
    logic [13:0] beat;
    logic [7:0]  wait_left;

    always_ff @(posedge aclk) begin
        if (!enable) begin
            beat          <= '0;
            wait_left     <= '0;
            m_axis_tvalid <= 1'b0;
        end else if (wait_left != 0) begin
            wait_left     <= wait_left - 1'b1;
            m_axis_tvalid <= 1'b0;
        end else begin
            wait_left     <= gap;
            m_axis_tvalid <= 1'b1;
            m_axis_tdata  <= {beat, 2'd3, beat, 2'd2, beat, 2'd1, beat, 2'd0};
            beat          <= beat + 1'b1;
        end
    end
endmodule
