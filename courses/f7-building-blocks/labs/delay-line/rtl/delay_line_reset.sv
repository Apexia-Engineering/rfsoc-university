// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The same delay as delay_line, with data reset as well. It simulates the same and costs WIDTH x DELAY
// flip-flops. RFSoC University, F7 module 4, for `make report`.

module delay_line_reset #(
    parameter int WIDTH = 32,
    parameter int DELAY = 20
) (
    input  logic             clk,
    input  logic             rst,
    input  logic [WIDTH-1:0] d,
    output logic [WIDTH-1:0] q
);

  logic [WIDTH-1:0] data[1:DELAY];

  always_ff @(posedge clk)
    for (int i = 1; i <= DELAY; i++)
      if (rst) data[i] <= '0;
      else data[i] <= (i == 1) ? d : data[i-1];

  assign q = data[DELAY];

endmodule
