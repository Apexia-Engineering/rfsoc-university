// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// TLAST on every fourth beat of a stream, for the exercise in 110 module 9.
// A beat counts only when it is taken: tvalid and tready high on the same edge.

`default_nettype none

module tlast_hold (
  input  wire clk,
  input  wire rst,
  input  wire tvalid,
  input  wire tready,
  output wire taken,
  output wire tlast
);

  reg [1:0] beat = 2'd0;

  assign taken = tvalid & tready;
  assign tlast = tvalid & (beat == 2'd3);

  always @(posedge clk)
    if (rst)        beat <= 2'd0;
    else if (taken) beat <= beat + 2'd1;

endmodule

`default_nettype wire
