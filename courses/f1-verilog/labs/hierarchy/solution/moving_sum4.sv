// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// moving_sum4: the sum of the newest four samples, y = x[n] + x[n-1] + x[n-2] + x[n-3].
// It is a four-tap FIR filter with every coefficient equal to 1.
// Built only from delay_reg and adder instances.

module moving_sum4 (
    input  logic       clk,
    input  logic       rst,  // synchronous, active high: forget the old samples
    input  logic [7:0] x,    // one unsigned sample per clock
    output logic [9:0] y     // combinational: the newest sample counts at once
);

  // The delay line: x1 is x one clock ago, x2 two clocks ago, x3 three.
  logic [7:0] x1, x2, x3;

  delay_reg #(.WIDTH(8)) u_dly1 (.clk(clk), .rst(rst), .d(x), .q(x1));
  delay_reg #(.WIDTH(8)) u_dly2 (.clk(clk), .rst(rst), .d(x1), .q(x2));
  delay_reg #(.WIDTH(8)) u_dly3 (.clk(clk), .rst(rst), .d(x2), .q(x3));

  // Two 8-bit numbers need 9 bits. Two 9-bit numbers need 10.
  logic [8:0] sum_new, sum_old;

  adder #(.WIDTH(8)) u_add_new (.a(x), .b(x1), .sum(sum_new));
  adder #(.WIDTH(8)) u_add_old (.a(x2), .b(x3), .sum(sum_old));
  adder #(.WIDTH(9)) u_add_all (.a(sum_new), .b(sum_old), .sum(y));

endmodule
