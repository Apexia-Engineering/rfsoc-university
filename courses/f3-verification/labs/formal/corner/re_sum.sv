// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The real part, ar br - ai bi. The same claim: 32 bits are enough to hold it.
module re_sum (
    input logic signed [15:0] ar,
    input logic signed [15:0] ai,
    input logic signed [15:0] br,
    input logic signed [15:0] bi
);
    logic signed [31:0] rr, ii;
    logic signed [32:0] exact;
    logic signed [31:0] kept;

    assign rr    = ar * br;
    assign ii    = ai * bi;
    assign exact = 33'(rr) - 33'(ii);
    assign kept  = exact[31:0];

`ifdef FORMAL
    always_comb assert (33'(kept) == exact);
`endif
endmodule
