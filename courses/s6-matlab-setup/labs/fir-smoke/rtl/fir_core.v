// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The smoke-test FIR by hand. The ports have the names HDL Coder gives them, so the same
// testbench runs this file and the one generated from matlab/fir_core.m.
//
// 16 taps, one sample per clock, output registered: validOut follows validIn by one clock.
// Sixteen products are added in one clock with no pipeline. That is fine for a smoke test
// and far too slow for a 300 MHz fabric.

`default_nettype none

module fir_core (
  input  wire               clk,
  input  wire               reset,        // asynchronous, active high: HDL Coder's default
  input  wire               clk_enable,
  input  wire signed [15:0] x,            // sfix16_En15
  input  wire               validIn,
  output wire               ce_out,
  output reg  signed [15:0] y,            // sfix16_En15
  output reg                validOut
);

  assign ce_out = clk_enable;

  // Coefficient k, sfix16_En15. The filter is symmetric, so only eight values are different.
  function automatic signed [15:0] h(input integer k);
    case (k < 8 ? k : 15 - k)
      0:       h = 16'sd78;
      1:       h = -16'sd30;
      2:       h = -16'sd390;
      3:       h = -16'sd817;
      4:       h = -16'sd273;
      5:       h = 16'sd2259;
      6:       h = 16'sd6231;
      default: h = 16'sd9325;
    endcase
  endfunction

  reg signed [15:0] taps [0:14];          // the 15 samples before this one
  reg signed [35:0] acc;                  // sfix36_En30: 32-bit products and 4 bits of growth
  integer k;

  always @* begin
    acc = x * h(0);
    for (k = 0; k < 15; k = k + 1)
      acc = acc + taps[k] * h(k + 1);
  end

  // Round half to even (MATLAB: Convergent), then saturate to 16 bits.
  wire signed [20:0] floored = acc[35:15];
  wire               up      = acc[14] & ((|acc[13:0]) | acc[15]);
  wire signed [20:0] rounded = floored + {20'd0, up};
  wire signed [15:0] sat     = (rounded > 21'sd32767)  ? 16'sd32767 :
                               (rounded < -21'sd32768) ? -16'sd32768 : rounded[15:0];

  always @(posedge clk or posedge reset) begin
    if (reset) begin
      for (k = 0; k < 15; k = k + 1)
        taps[k] <= 16'sd0;
      y        <= 16'sd0;
      validOut <= 1'b0;
    end else if (clk_enable) begin
      validOut <= validIn;
      if (validIn) begin
        for (k = 14; k > 0; k = k - 1)
          taps[k] <= taps[k-1];
        taps[0] <= x;
        y       <= sat;
      end
    end
  end

endmodule

`default_nettype wire
