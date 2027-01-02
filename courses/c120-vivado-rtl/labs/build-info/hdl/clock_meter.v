// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// clock_meter: how many edges another clock makes in WINDOW clocks of this one.
// RFSoC University, 120 module 14.
//
// With a 100 MHz clk and WINDOW = 100000, that is one millisecond, so the count is the
// other clock's frequency in kHz. A clock that is not there reads 0.
//
// The counter crosses in Gray code. Between two edges of clk it may move several steps,
// but at any instant only one bit is changing, so the value that is caught is at most
// one step out. That holds while the wires differ by less than one period of meas_clk,
// which is what the set_max_delay in rf.xdc is for.

`default_nettype none

module clock_meter #(
  parameter integer WINDOW = 100000
) (
  input  wire        clk,
  input  wire        rst,
  input  wire        meas_clk,
  output reg  [23:0] count
);

  reg [23:0] bin = 24'd0, gray = 24'd0;              // on meas_clk
  (* ASYNC_REG = "TRUE" *) reg [23:0] gray_s1 = 24'd0, gray_s2 = 24'd0;

  always @(posedge meas_clk) begin
    bin  <= bin + 24'd1;
    gray <= bin ^ (bin >> 1);
  end

  function [23:0] to_bin(input [23:0] g);
    integer k;
    begin
      to_bin[23] = g[23];
      for (k = 22; k >= 0; k = k - 1) to_bin[k] = to_bin[k+1] ^ g[k];
    end
  endfunction

  reg [23:0] now = 24'd0, last = 24'd0;
  reg [23:0] tick = 24'd0;

  always @(posedge clk) begin
    gray_s1 <= gray;
    gray_s2 <= gray_s1;
    now     <= to_bin(gray_s2);
    tick    <= tick + 24'd1;
    if ({8'd0, tick} == WINDOW - 1) begin
      tick   <= 24'd0;
      last   <= now;
      count  <= now - last;                          // right across the wrap, like any counter
    end
    if (rst) begin
      tick  <= 24'd0;
      count <= 24'd0;
    end
  end

endmodule

`default_nettype wire
