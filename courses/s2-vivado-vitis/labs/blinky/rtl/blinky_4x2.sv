// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The blinky on the RFSoC 4x2's pins. The clock arrives on two wires, so it needs a
// differential input buffer (IBUFDS) before the global clock buffer (BUFG).
`timescale 1ns / 1ps
`default_nettype none

module blinky_4x2 (
    input  wire logic       sys_clk_p,  // 100 MHz from the Si5395, always running
    input  wire logic       sys_clk_n,
    input  wire logic       urst_n,     // the URST button, low while pressed
    output      logic [3:0] led         // the four white LEDs, high is on
);

  logic clk_in;
  logic clk;

  IBUFDS clk_ibuf (
      .I (sys_clk_p),
      .IB(sys_clk_n),
      .O (clk_in)
  );

  BUFG clk_bufg (
      .I(clk_in),
      .O(clk)
  );

  blinky #(
      .CLK_HZ(100_000_000)
  ) core (
      .clk,
      .rst_n(urst_n),
      .led
  );

endmodule

`default_nettype wire
