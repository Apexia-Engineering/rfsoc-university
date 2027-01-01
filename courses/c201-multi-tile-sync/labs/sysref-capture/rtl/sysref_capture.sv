// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Capture PL SYSREF once, on the PL clock, then move it to the AXI4-Stream clock.
// pl_clk and fab_clk must be related: fab_clk comes from an MMCM fed by pl_clk.

module sysref_capture #(
    parameter int FAB_STAGES = 2  // 2 or more
) (
    input  logic pl_clk,
    input  logic fab_clk,
    input  logic sysref_in,
    output logic user_sysref,
    output logic sysref_rise
);

    // One flip-flop, in the input pad, so the path of the data is the same in every build.
    (* IOB = "TRUE" *) logic captured = 1'b0;
    logic [FAB_STAGES-1:0] pipe = '0;
    logic last = 1'b0;

    // This register decides which clock edge SYSREF belongs to. Nothing after it can change that.
    always_ff @(posedge pl_clk) captured <= sysref_in;

    always_ff @(posedge fab_clk) begin
        pipe <= {pipe[FAB_STAGES-2:0], captured};
        last <= pipe[FAB_STAGES-1];
    end

    assign user_sysref = pipe[FAB_STAGES-1];
    assign sysref_rise = pipe[FAB_STAGES-1] & ~last;

endmodule
