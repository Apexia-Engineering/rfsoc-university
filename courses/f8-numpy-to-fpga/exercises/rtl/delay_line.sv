// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// delay_line: the memory of a three-point filter, and nothing else.
// RFSoC University, F8 module 1. tools/check_waves.py simulates this file to
// prove the answer to the delay-line timing puzzle.
module delay_line (
  input  logic       clk,
  input  logic       rst,
  input  logic [7:0] x,
  output logic [7:0] d1,
  output logic [7:0] d2
);

  always_ff @(posedge clk) begin
    if (rst) begin
      d1 <= 0;
      d2 <= 0;
    end else begin
      d1 <= x;
      d2 <= d1;
    end
  end

endmodule
