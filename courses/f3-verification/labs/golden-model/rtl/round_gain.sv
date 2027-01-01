// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// round_gain: multiplies a stream of samples by a gain. RFSoC University, F3 module 2.
//
//   in_data and out_data are Q1.15: 16 bits, where 32768 would be 1.0.
//   gain is Q2.14: 16 bits, where 16384 is 1.0, so it runs from -2 to just under +2.
//   The exact product is rounded to the nearest 16-bit step. A product exactly halfway
//   between two steps goes up, towards plus infinity.
//   Results that do not fit are clipped to -32768 or 32767.
//   out_data and out_valid follow in_data and in_valid two clocks later.
module round_gain (
    input  logic               clk,
    input  logic               rst,       // synchronous, active high: empties the pipeline
    input  logic signed [15:0] in_data,
    input  logic signed [15:0] gain,
    input  logic               in_valid,
    output logic signed [15:0] out_data,
    output logic               out_valid
);
    logic signed [31:0] product;          // exact
    logic signed [32:0] nudged;           // plus half an output step
    logic signed [18:0] scaled;           // 14 bits dropped, not clipped yet
    logic               valid_1;

    assign nudged = 33'(product) + 33'sd8192;
    assign scaled = 19'(nudged >>> 14);

    always_ff @(posedge clk) begin
        product <= in_data * gain;
        if (scaled > 19'sd32767) begin
            out_data <= 16'sh7FFF;
        end else if (scaled < -19'sd32768) begin
            out_data <= 16'sh8000;
        end else begin
            out_data <= scaled[15:0];
        end
        if (rst) begin
            valid_1   <= 1'b0;
            out_valid <= 1'b0;
        end else begin
            valid_1   <= in_valid;
            out_valid <= valid_1;
        end
    end
endmodule
