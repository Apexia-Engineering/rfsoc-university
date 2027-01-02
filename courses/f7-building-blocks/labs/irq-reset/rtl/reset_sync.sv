// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Brings an active-low reset into a clock domain. The output falls at once, with
// no clock needed, and rises only on a clock edge, STAGES edges after the input.
module reset_sync #(
    parameter int STAGES = 3
) (
    input  logic clk,
    input  logic arst_n,                   // from anywhere: another clock, a pin, the PS
    output logic rst_n
);
    (* ASYNC_REG = "TRUE" *) logic [STAGES-1:0] chain;

    always_ff @(posedge clk or negedge arst_n) begin
        if (!arst_n) chain <= '0;
        else         chain <= {chain[STAGES-2:0], 1'b1};
    end

    assign rst_n = chain[STAGES-1];
endmodule
