// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// delay_line: hold a stream back by DELAY clocks, so it lines up with a slower path beside it.
// RFSoC University, F7 module 4 (reference answer).
//
//   q(n + DELAY) = d(n) and out_valid(n + DELAY) = in_valid(n)
//   After rst, out_valid stays low until something valid has passed all the way through.
//   q is only meaningful while out_valid is high, so the data needs no reset.

module delay_line #(
    parameter int WIDTH = 32,
    parameter int DELAY = 20
) (
    input  logic             clk,
    input  logic             rst,        // synchronous
    input  logic             in_valid,
    input  logic [WIDTH-1:0] d,
    output logic             out_valid,
    output logic [WIDTH-1:0] q
);

  logic [WIDTH-1:0] data [1:DELAY];
  logic             valid[1:DELAY];

  always_ff @(posedge clk) begin
    data[1] <= d;                       // no reset: this can be an SRL
    for (int i = 2; i <= DELAY; i++) data[i] <= data[i-1];

    for (int i = 1; i <= DELAY; i++)    // valid is control, so it is reset
      if (rst) valid[i] <= 1'b0;
      else valid[i] <= (i == 1) ? in_valid : valid[i-1];
  end

  assign q         = data[DELAY];
  assign out_valid = valid[DELAY];

endmodule
