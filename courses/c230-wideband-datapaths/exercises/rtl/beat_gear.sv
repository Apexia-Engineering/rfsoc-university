// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// beat_gear: two narrow words in, one wide word out. Here 4 and 8 bits; in the lab, 256 and 512.
// RFSoC University, 230 module 5.

module beat_gear (
    input  logic       clk,
    input  logic       rst,
    input  logic       in_valid,
    input  logic [3:0] d,
    output logic       out_valid,
    output logic [7:0] q            // the older word in the low half
);
    logic       second;
    logic [3:0] first;

    always_ff @(posedge clk) begin
        out_valid <= 1'b0;
        if (in_valid) begin
            second <= ~second;
            if (!second) first <= d;
            else begin
                q         <= {d, first};
                out_valid <= 1'b1;
            end
        end
        if (rst) begin
            second    <= 1'b0;
            out_valid <= 1'b0;
        end
    end
endmodule
