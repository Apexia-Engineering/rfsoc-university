// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Watch a captured SYSREF: measure its period in clocks and say when it is wrong.

module sysref_monitor #(
    parameter int EXPECT = 100,
    parameter int GOOD   = 4
) (
    input  logic        clk,
    input  logic        rst,
    input  logic        sysref_rise,
    output logic [15:0] period,
    output logic        locked,
    output logic [15:0] errors
);

    localparam logic [15:0] WANT = 16'(EXPECT);
    localparam logic [15:0] TIMEOUT = 16'(2 * EXPECT - 1);
    localparam logic [7:0] FULL = 8'(GOOD);

    logic [15:0] count = '0;
    logic        seen = 1'b0;
    logic [7:0]  streak = '0;
    logic [15:0] length;

    // count is 0 in the first clock after an edge, so the period is one more than it reads.
    assign length = count + 16'd1;

    always_ff @(posedge clk) begin
        if (rst) begin
            count  <= '0;
            seen   <= 1'b0;
            streak <= '0;
            period <= '0;
            errors <= '0;
        end else if (sysref_rise) begin
            count <= '0;
            seen  <= 1'b1;
            if (seen) begin
                period <= length;
                if (length == WANT) begin
                    if (streak != FULL) streak <= streak + 8'd1;
                end else begin
                    streak <= '0;
                    errors <= errors + 16'd1;
                end
            end
        end else if (count == TIMEOUT) begin
            // SYSREF has stopped. Forget the last edge, so its return is not counted as a bad period.
            streak <= '0;
            seen   <= 1'b0;
        end else begin
            count <= length;
        end
    end

    assign locked = (streak == FULL);

endmodule
