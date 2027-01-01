// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// cmult: a complex multiplier, the heart of every digital mixer. RFSoC University, F3 module 4.
//
//   p = (ar + j ai) (br + j bi), all numbers Q1.15
//   pr = ar br - ai bi     pi = ar bi + ai br
//   Each part is rounded to 16 bits, ties going up, and clipped to -32768 or 32767.
//   Results follow their inputs by three clocks.
module cmult (
    input  logic               clk,
    input  logic               rst,       // synchronous, active high: empties the pipeline
    input  logic               in_valid,
    input  logic signed [15:0] ar,
    input  logic signed [15:0] ai,
    input  logic signed [15:0] br,
    input  logic signed [15:0] bi,
    output logic               out_valid,
    output logic signed [15:0] pr,
    output logic signed [15:0] pi
);
    logic signed [31:0] rr, ii, ri, ir;   // the four products, exact
    logic signed [32:0] sum_r, sum_i;     // one bit more, because two products are added
    logic signed [33:0] half_r, half_i;   // plus half an output step
    logic        [1:0]  valid;

    assign half_r = 34'(sum_r) + 34'sd16384;
    assign half_i = 34'(sum_i) + 34'sd16384;

    function automatic logic signed [15:0] clip(input logic signed [33:0] v);
        if (v > 34'sd1073741823) begin            // 32768 x 32768 - 1
            clip = 16'sh7FFF;
        end else if (v < -34'sd1073741824) begin
            clip = 16'sh8000;
        end else begin
            clip = v[30:15];
        end
    endfunction

    always_ff @(posedge clk) begin
        rr    <= ar * br;
        ii    <= ai * bi;
        ri    <= ar * bi;
        ir    <= ai * br;
        sum_r <= 33'(rr) - 33'(ii);
        sum_i <= 33'(ri) + 33'(ir);
        pr    <= clip(half_r);
        pi    <= clip(half_i);
        if (rst) begin
            valid     <= 2'b00;
            out_valid <= 1'b0;
        end else begin
            valid     <= {valid[0], in_valid};
            out_valid <= valid[1];
        end
    end
endmodule
