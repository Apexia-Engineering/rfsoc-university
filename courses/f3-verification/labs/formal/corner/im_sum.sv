// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The imaginary part of a complex product, ar bi + ai br, for any 16-bit inputs.
// Claim: 32 bits are enough to hold it. Is that true?
module im_sum (
    input logic signed [15:0] ar,
    input logic signed [15:0] ai,
    input logic signed [15:0] br,
    input logic signed [15:0] bi
);
    logic signed [31:0] ri, ir;
    logic signed [32:0] exact;
    logic signed [31:0] kept;

    assign ri    = ar * bi;
    assign ir    = ai * br;
    assign exact = 33'(ri) + 33'(ir);
    assign kept  = exact[31:0];

`ifdef FORMAL
    always_comb assert (33'(kept) == exact);
`endif
endmodule
