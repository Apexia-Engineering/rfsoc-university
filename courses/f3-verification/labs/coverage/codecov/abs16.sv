// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// abs16: the absolute value of a 16-bit sample, one clock later. It has a bug, on purpose.
module abs16 (
    input  logic               clk,
    input  logic signed [15:0] x,
    output logic signed [15:0] y
);
    always_ff @(posedge clk) begin
        if (x < 0) begin
            y <= -x;
        end else begin
            y <= x;
        end
    end
endmodule
