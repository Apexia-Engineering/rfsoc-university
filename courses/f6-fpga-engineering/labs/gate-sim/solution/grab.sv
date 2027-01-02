// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// grab: remember d from the moment strobe goes high, until the next time it does.
// RFSoC University, F6 module 3. Reference answer: a register and an edge detector.
module grab (
    input  logic       clk,
    input  logic       strobe,  // synchronous to clk, high for one or more clocks
    input  logic [7:0] d,
    output logic [7:0] q
);

  logic strobe_q = 1'b0;

  always_ff @(posedge clk) begin
    strobe_q <= strobe;
    if (strobe && !strobe_q) q <= d;
  end

endmodule
