// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// A register at a quarter of the clock rate, the way both tools build one: the same clock, and an
// enable that is high for one clock in four.
`default_nettype none
module ce_register (
  input  wire       clk,
  input  wire       rst,
  input  wire [3:0] x,
  output wire       ce_4,
  output reg  [3:0] y
);
  reg [1:0] count;
  assign ce_4 = (count == 2'd3);
  always @(posedge clk) begin
    count <= rst ? 2'd0 : count + 2'd1;
    if (rst)       y <= 4'd0;
    else if (ce_4) y <= x;
  end
endmodule
`default_nettype wire
