// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// tick5: a pulse every five enabled clocks. For the timing puzzle in F1 module 4.

module tick5 (
    input  logic       clk,
    input  logic       rst,
    input  logic       en,
    output logic [2:0] count,
    output logic       tick
);

  assign tick = en && (count == 3'd4);  // the fifth of five: 0, 1, 2, 3, 4

  always_ff @(posedge clk) begin
    if (rst) begin
      count <= 3'd0;
    end else if (en) begin
      count <= tick ? 3'd0 : count + 3'd1;
    end
  end

endmodule
