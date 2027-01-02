// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// mult_core: stands in for a vendor's multiplier IP. Do not edit it: you cannot
// edit real IP either. p is a times b, LATENCY clocks later, with no valid bit
// and no reset, like many cores of this kind. RFSoC University, F6 module 6.
module mult_core #(
    parameter int LATENCY = 3
) (
    input  logic        clk,
    input  logic [15:0] a,
    input  logic [15:0] b,
    output logic [31:0] p
);

  logic signed [31:0] pipe[1:LATENCY];

  always_ff @(posedge clk) begin
    pipe[1] <= signed'(a) * signed'(b);
    for (int i = 2; i <= LATENCY; i++) pipe[i] <= pipe[i-1];
  end

  assign p = pipe[LATENCY];

endmodule
