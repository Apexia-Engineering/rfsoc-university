// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Measure one tile's latency: how many clocks after PL SYSREF does the sample that the
// analog SYSREF marked come out of the FIFO, and in which lane of the word is it?

module marker_meter #(
    parameter int LANES = 8
) (
    input  logic             clk,
    input  logic             rst,
    input  logic             sysref_rise,
    input  logic [LANES-1:0] marker,
    output logic [7:0]       count,
    output logic [3:0]       lane,
    output logic             done
);

    logic [7:0] running = '0;
    logic [7:0] now;

    // The clock that carries SYSREF is clock 0.
    assign now = sysref_rise ? 8'd0 : running;

    always_ff @(posedge clk) begin
        if (rst) begin
            running <= '0;
            count   <= '0;
            lane    <= '0;
            done    <= 1'b0;
        end else begin
            running <= now + 8'd1;
            if (|marker) begin
                count <= now;
                done  <= 1'b1;
                for (int i = 0; i < LANES; i++) if (marker[i]) lane <= 4'(i);
            end
        end
    end

endmodule
