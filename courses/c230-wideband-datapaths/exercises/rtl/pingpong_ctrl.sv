// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// pingpong_ctrl: which buffer is being filled, which is full, and whether one was overwritten.
// RFSoC University, 230 module 4.
//
// `filled` pulses when the writer finishes a buffer; it goes straight on to the other one.
// `freed` pulses when the reader has finished with the buffer it was given.

module pingpong_ctrl (
    input  logic clk,
    input  logic rst,
    input  logic filled,
    input  logic freed,
    output logic wbuf,      // the buffer the writer is filling now
    output logic full,      // the other one is full and waiting, or being read
    output logic overrun    // sticky: a full buffer was overwritten before the reader was done
);
    always_ff @(posedge clk) begin
        if (rst) begin
            wbuf    <= 1'b0;
            full    <= 1'b0;
            overrun <= 1'b0;
        end else begin
            if (filled) begin
                wbuf <= ~wbuf;
                full <= 1'b1;
                if (full && !freed) overrun <= 1'b1;
            end else if (freed) begin
                full <= 1'b0;
            end
        end
    end
endmodule
