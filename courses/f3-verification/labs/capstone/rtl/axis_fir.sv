// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// axis_fir: an 8-tap low-pass filter on an AXI4-Stream. RFSoC University, F3 module 8.
//
//   1. y[n] = h[0] x[n] + h[1] x[n-1] + ... + h[7] x[n-7], with samples and taps in Q1.15 and
//      h = -1024, -1536, 4608, 14336, 14336, 4608, -1536, -1024.
//   2. The exact sum is rounded to 16 bits, ties going up, and clipped to -32768 or 32767.
//   3. One beat comes out for each beat that goes in, with the same tlast. The filter does not
//      start afresh at a packet boundary.
//   4. Gaps and backpressure change when results come out, never what they are.
//   5. Both sides follow the AXI4-Stream rules. With nobody waiting, one beat moves per clock.
//   6. A reset clears the filter's memory, so the next sample sees seven zeros before it.
//
// It is written to be read, not to be fast: all eight products are added in one clock.
module axis_fir (
    input  logic               clk,
    input  logic               rst,       // synchronous, active high
    input  logic signed [15:0] s_tdata,
    input  logic               s_tlast,
    input  logic               s_tvalid,
    output logic               s_tready,
    output logic signed [15:0] m_tdata,
    output logic               m_tlast,
    output logic               m_tvalid,
    input  logic               m_tready
);
    logic signed [15:0] x [8];            // x[0] is the newest sample
    logic               x_valid, x_last;
    logic               move;             // the pipeline advances on this clock
    logic signed [34:0] sum;              // 32 bits for a product and 3 more for eight of them
    logic signed [34:0] half;

    assign move     = !m_tvalid || m_tready;
    assign s_tready = move;

    function automatic logic signed [31:0] times(input logic signed [15:0] a, input logic signed [15:0] h);
        times = a * h;
    endfunction

    assign sum = 35'(times(x[0], -16'sd1024)) + 35'(times(x[1], -16'sd1536))
               + 35'(times(x[2], 16'sd4608))  + 35'(times(x[3], 16'sd14336))
               + 35'(times(x[4], 16'sd14336)) + 35'(times(x[5], 16'sd4608))
               + 35'(times(x[6], -16'sd1536)) + 35'(times(x[7], -16'sd1024));
    assign half = sum + 35'sd16384;

    always_ff @(posedge clk) begin
        if (rst) begin
            x_valid  <= 1'b0;
            m_tvalid <= 1'b0;
            for (int k = 0; k < 8; k++) begin
                x[k] <= 16'sd0;
            end
        end else if (move) begin
            x_valid <= s_tvalid;
            x_last  <= s_tlast;
            if (s_tvalid) begin
                x[0] <= s_tdata;
                for (int k = 1; k < 8; k++) begin
                    x[k] <= x[k-1];
                end
            end
            m_tvalid <= x_valid;
            m_tlast  <= x_last;
            if (half > 35'sd1073741823) begin
                m_tdata <= 16'sh7FFF;
            end else if (half < -35'sd1073741824) begin
                m_tdata <= 16'sh8000;
            end else begin
                m_tdata <= half[30:15];
            end
        end
    end
endmodule
