// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The counting half of an 8-word FIFO, with a bug: it accepts one word too many.
// The fault needs nine writes to show, so a bounded check that looks at fewer clocks says PASS.
module fifo_level (
    input  logic       clk,
    input  logic       rst,
    input  logic       wr,
    input  logic       rd,
    output logic [3:0] level,
    output logic       full,
    output logic       empty
);
    assign full  = level > 4'd8;          // the bug: this should be level == 8
    assign empty = level == 4'd0;

    always_ff @(posedge clk) begin
        if (rst) begin
            level <= 4'd0;
        end else if (wr && !full && !(rd && !empty)) begin
            level <= level + 4'd1;
        end else if (rd && !empty && !(wr && !full)) begin
            level <= level - 4'd1;
        end
    end

`ifdef FORMAL
    logic started = 1'b0;
    always_ff @(posedge clk) started <= 1'b1;
    always_comb if (!started) assume (rst);
    always_ff @(posedge clk) begin
        if (started && !rst) begin
            assert (level <= 4'd8);
        end
    end
`endif
endmodule
