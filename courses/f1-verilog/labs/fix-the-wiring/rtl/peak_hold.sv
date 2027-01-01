// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// peak_hold: the module from the first-circuit lab, unchanged. Given.
// It remembers the largest sample seen since the last reset.
// The comparison is a wire: it has no memory and is always right about "now".
// The peak is a register: it changes only at a rising edge of clk.

module peak_hold (
    input  logic       clk,
    input  logic       rst,     // synchronous, active high: peak goes back to 0
    input  logic [7:0] x,       // one unsigned sample per clock
    output logic       bigger,  // this cycle's x beats the peak so far
    output logic [7:0] peak
);

  assign bigger = x > peak;

  always_ff @(posedge clk) begin
    if (rst) begin
      peak <= 8'd0;
    end else if (bigger) begin
      peak <= x;
    end
  end

endmodule
