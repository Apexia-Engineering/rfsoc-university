// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// level_bar: drives eight LEDs as a level meter.
//   level 0 lights none, level 1 the lowest, and so on. Levels 7 and up light the lowest seven.
//   over lights the top LED as well, whatever the level is.
//   With on low, every LED is dark.
// It works for the levels somebody tried. It also has two latches. Find and remove them.

module level_bar (
    input  logic       on,
    input  logic [3:0] level,
    input  logic       over,
    output logic [7:0] bar
);

  logic [6:0] lit;

  always_comb begin
    case (level)
      4'd0: lit = 7'b0000000;
      4'd1: lit = 7'b0000001;
      4'd2: lit = 7'b0000011;
      4'd3: lit = 7'b0000111;
      4'd4: lit = 7'b0001111;
      4'd5: lit = 7'b0011111;
      4'd6: lit = 7'b0111111;
      4'd7: lit = 7'b1111111;
    endcase
  end

  always_comb begin
    if (on) begin
      bar = {over, lit};
    end
  end

endmodule
