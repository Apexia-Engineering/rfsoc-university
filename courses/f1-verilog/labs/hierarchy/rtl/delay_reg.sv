// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// delay_reg: delays a word by one clock. Given; you do not need to change it.

module delay_reg #(
    parameter int WIDTH = 8
) (
    input  logic             clk,
    input  logic             rst,  // synchronous, active high
    input  logic [WIDTH-1:0] d,
    output logic [WIDTH-1:0] q
);

  always_ff @(posedge clk) begin
    if (rst) begin
      q <= '0;  // all bits zero, whatever WIDTH is
    end else begin
      q <= d;
    end
  end

endmodule
