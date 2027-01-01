// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// iddr_model: what an input DDR register does, for free simulators.
// RFSoC University, F6 module 12. Given.
//
// One bit is taken on each edge of c. Both come out together after the next rising
// edge: q1 is the bit taken on the rising edge, q2 the one taken on the falling edge
// after it. That is IDDRE1's SAME_EDGE_PIPELINED mode. The real primitive adds
// more cycles of delay; simulate with AMD's own model before you count on a latency.

module iddr_model #(
    parameter int WINDOW_PS = 0  // random capture this close to an edge, see meta_ff
) (
    input  logic c,
    input  logic d,
    output logic q1,
    output logic q2
);

  logic rise, fall, c_n;

  assign c_n = ~c;

  meta_ff #(.WINDOW_PS(WINDOW_PS), .SEED(21)) on_rise (.clk(c), .d(d), .q(rise));
  meta_ff #(.WINDOW_PS(WINDOW_PS), .SEED(22)) on_fall (.clk(c_n), .d(d), .q(fall));

  initial begin
    q1 = 1'b0;
    q2 = 1'b0;
  end

  always_ff @(posedge c) begin
    q1 <= rise;
    q2 <= fall;
  end

endmodule
