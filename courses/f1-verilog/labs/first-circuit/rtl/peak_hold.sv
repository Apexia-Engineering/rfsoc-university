// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// peak_hold: remembers the largest sample seen since the last reset.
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

  // TODO: describe the register. At every rising edge of clk:
  //   if rst is high, peak becomes 0
  //   otherwise, if bigger is high, peak becomes x
  //   otherwise peak keeps its value, which you get by saying nothing
  always_ff @(posedge clk) begin
    peak <= 8'd0;
  end

endmodule
