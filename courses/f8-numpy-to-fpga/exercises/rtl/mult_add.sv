// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// mult_add: y = a * b + c in two pipeline stages. c takes a register of its own
// so that it meets the product it belongs to.
// RFSoC University, F8 module 6. tools/check_waves.py simulates this file to
// prove the answer to the balancing timing puzzle.
module mult_add (
  input  logic       clk,
  input  logic       rst,
  input  logic [3:0] a,
  input  logic [3:0] b,
  input  logic [3:0] c,
  output logic [7:0] p,
  output logic [3:0] c1,
  output logic [7:0] y
);

  always_ff @(posedge clk) begin
    if (rst) begin
      p  <= 0;
      c1 <= 0;
      y  <= 0;
    end else begin
      p  <= a * b;
      c1 <= c;
      y  <= p + 8'(c1);
    end
  end

endmodule
