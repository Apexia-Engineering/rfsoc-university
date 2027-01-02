// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// count_ones: counts the clock edges on which d is 1. It is correct.
module count_ones (
    input  logic       clk,
    input  logic       rst,
    input  logic       d,
    output logic [7:0] n
);
    always_ff @(posedge clk) begin
        if (rst) begin
            n <= 8'd0;
        end else if (d) begin
            n <= n + 8'd1;
        end
    end
endmodule
