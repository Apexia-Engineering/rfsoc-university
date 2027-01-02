// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// reset_tree: one reset for each clock of a converter design.
// RFSoC University, 120 module 8 (your turn).
//
//   axi_clk   registers, from the PS. Always running
//   rf_clk    the stream clock of a converter tile. Starts when software sets up the clock chips
//   dma_clk   the memory side, from an MMCM. Good when dma_locked is high
//
// Each output goes low at once when ext_rst_n falls or its clock is not good, and goes high
// on an edge of its own clock. One domain losing its clock leaves the other two running.

`default_nettype none

module reset_tree #(
  parameter integer SYNC = 4,
  parameter integer HOLD = 16
) (
  input  wire ext_rst_n,               // from the PS, or a button. Belongs to no clock here
  input  wire axi_clk,
  input  wire rf_clk,
  input  wire rf_good,                 // the tile has started and its clock is steady
  input  wire dma_clk,
  input  wire dma_locked,              // `locked` of the Clocking Wizard

  output wire axi_aresetn,
  output wire rf_aresetn,
  output wire dma_aresetn
);

  // Your turn. This works in most simulations and in most builds: one good bridge, and its
  // output sent to everybody. Give each clock its own, and let each wait for its own clock.
  reset_bridge #(.SYNC(SYNC), .HOLD(HOLD)) axi_bridge
    (.clk(axi_clk), .good_n(ext_rst_n), .aresetn(axi_aresetn));

  assign rf_aresetn  = axi_aresetn;
  assign dma_aresetn = axi_aresetn;

endmodule

`default_nettype wire
