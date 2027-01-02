// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// packet_sum: adds up the samples of a packet and sends out one total.
// Radio engineers call this block "integrate and dump". RFSoC University, F3 module 1.
//
//   A sample moves on a clock edge where s_valid and s_ready are both 1.
//   s_last marks the last sample of a packet. Packets have 1 to 256 samples.
//   One clock after the last sample, m_valid rises with the total on m_sum.
//   m_valid and m_sum then hold until an edge where m_ready is 1.
//   While a total is waiting to be taken, s_ready is 0.
module packet_sum (
    input  logic               clk,
    input  logic               rst,       // synchronous, active high
    input  logic signed [15:0] s_data,
    input  logic               s_last,
    input  logic               s_valid,
    output logic               s_ready,
    output logic signed [23:0] m_sum,     // 16 bits plus 8: 256 samples can never overflow it
    output logic               m_valid,
    input  logic               m_ready
);
    logic signed [23:0] acc;              // the total so far
    logic signed [23:0] next_acc;
    logic               take;

    assign s_ready  = !m_valid || m_ready;
    assign take     = s_valid && s_ready;
    assign next_acc = acc + 24'(s_data);

    always_ff @(posedge clk) begin
        if (rst) begin
            acc     <= '0;
            m_sum   <= '0;
            m_valid <= 1'b0;
        end else begin
            if (m_ready) begin
                m_valid <= 1'b0;
            end
            if (take && s_last) begin
                m_sum   <= next_acc;
                m_valid <= 1'b1;
                acc     <= '0;
            end else if (take) begin
                acc     <= next_acc;
            end
        end
    end
endmodule
