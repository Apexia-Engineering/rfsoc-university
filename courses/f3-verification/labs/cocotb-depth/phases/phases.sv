// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The smallest design with one register and one piece of combinational logic.
module phases (
    input  logic       clk,
    input  logic [7:0] d,
    output logic [7:0] q,                 // a register
    output logic [7:0] d_plus_1           // combinational
);
    assign d_plus_1 = d + 8'd1;
    always_ff @(posedge clk) q <= d;
endmodule
