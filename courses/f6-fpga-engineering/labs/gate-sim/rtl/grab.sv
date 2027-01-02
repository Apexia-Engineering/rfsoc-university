// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// grab: remember d from the moment strobe goes high, until the next time it does.
// RFSoC University, F6 module 3. STARTER: it passes at RTL and fails as gates.
module grab (
    input  logic       clk,
    input  logic       strobe,  // synchronous to clk, high for one or more clocks
    input  logic [7:0] d,
    output logic [7:0] q
);

  always @(strobe) begin
    if (strobe) q = d;
  end

endmodule
