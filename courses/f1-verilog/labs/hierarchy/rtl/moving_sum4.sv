// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// moving_sum4: the sum of the newest four samples, y = x[n] + x[n-1] + x[n-2] + x[n-3].
// It is a four-tap FIR filter with every coefficient equal to 1.
// Build it only from delay_reg and adder instances.

module moving_sum4 (
    input  logic       clk,
    input  logic       rst,  // synchronous, active high: forget the old samples
    input  logic [7:0] x,    // one unsigned sample per clock
    output logic [9:0] y     // combinational: the newest sample counts at once
);

  // The delay line: x1 is x one clock ago, x2 two clocks ago, x3 three.
  logic [7:0] x1, x2, x3;

  delay_reg #(.WIDTH(8)) u_dly1 (.clk(clk), .rst(rst), .d(x), .q(x1));
  // TODO: two more delay_reg instances, for x2 and x3

  // TODO: declare the two partial sums, with enough bits
  // TODO: three adder instances: x + x1, x2 + x3, and the sum of those two
  assign x2 = '0;
  assign x3 = '0;
  assign y  = '0;

endmodule
