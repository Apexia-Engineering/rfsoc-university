// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Four LEDs that tell you what works. RFSoC University, S2 module 11.
//   led[0]  on for half a second, off for half a second: the clock runs, at the right rate
//   led[1]  the opposite of led[0]
//   led[2]  on while the reset button is held: an input works
//   led[3]  always on: the bitstream is loaded and the pins are right
`timescale 1ns / 1ps
`default_nettype none

module blinky #(
    parameter int unsigned CLK_HZ = 100_000_000
) (
    input  wire logic       clk,
    input  wire logic       rst_n,  // a button, low while pressed
    output      logic [3:0] led
);

  localparam int unsigned HALF = CLK_HZ / 2;  // clock cycles in half a second
  localparam int unsigned W = $clog2(HALF);

  // The button has no clock of its own, so it passes through two flip-flops first.
  (* ASYNC_REG = "TRUE" *) logic [1:0] rst_sync = 2'b11;
  logic [W-1:0] count = '0;
  logic         phase = 1'b0;

  always_ff @(posedge clk) begin
    rst_sync <= {rst_sync[0], rst_n};
    if (!rst_sync[1]) begin
      count <= '0;
      phase <= 1'b0;
    end else if (count == W'(HALF - 1)) begin
      count <= '0;
      phase <= ~phase;
    end else begin
      count <= count + 1'b1;
    end
  end

  assign led[0] = phase;
  assign led[1] = ~phase;
  assign led[2] = ~rst_sync[1];
  assign led[3] = 1'b1;

endmodule

`default_nettype wire
