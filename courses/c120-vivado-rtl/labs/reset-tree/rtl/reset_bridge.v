// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// reset_bridge: into reset at once, out of reset on a clock edge.
// RFSoC University, 120 module 8. Complete: you use it in reset_tree.
//
//   good_n      low puts the domain in reset, with or without a clock. It may come from anywhere
//   aresetn     high HOLD clocks after good_n has been high for SYNC clocks

`default_nettype none

module reset_bridge #(
  parameter integer SYNC = 4,
  parameter integer HOLD = 16
) (
  input  wire clk,
  input  wire good_n,
  output reg  aresetn
);

  (* ASYNC_REG = "TRUE" *) reg [SYNC-1:0] sync;
  reg [7:0] held;
  localparam [7:0] LAST = HOLD[7:0] - 8'd1;

  always @(posedge clk or negedge good_n) begin
    if (!good_n)
      sync <= {SYNC{1'b0}};
    else
      sync <= {sync[SYNC-2:0], 1'b1};
  end

  wire sync_n = sync[SYNC-1];          // falls at once, rises on a clock edge

  always @(posedge clk or negedge sync_n) begin
    if (!sync_n) begin
      held    <= 8'd0;
      aresetn <= 1'b0;
    end else if (held == LAST)
      aresetn <= 1'b1;
    else
      held <= held + 8'd1;
  end

endmodule

`default_nettype wire
