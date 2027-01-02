// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A stand-in for a filter that HDL Coder generated: same port names, same rules.
//   clk_enable freezes every register, valid ones too.
//   validOut follows validIn by five enabled clocks. Nothing outside needs to know the five.
//
// 16 taps, symmetric, sfix16_En15 in and out, rounded half to even and saturated.

`default_nettype none

module fir_dut (
  input  wire               clk,
  input  wire               reset,                 // asynchronous, active high
  input  wire               clk_enable,
  input  wire signed [15:0] dataIn,
  input  wire               validIn,
  output wire               ce_out,
  output reg  signed [15:0] dataOut,
  output reg                validOut
);

  assign ce_out = clk_enable;

  function automatic signed [15:0] h(input integer k);
    case (k)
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

  reg signed [15:0] tap  [0:15];
  reg signed [16:0] pair [0:7];
  reg signed [32:0] prod [0:7];
  reg signed [35:0] sum;
  reg        [3:0]  v;
  reg signed [35:0] total;
  integer i;

  always @* begin
    total = 36'sd0;
    for (i = 0; i < 8; i = i + 1)
      total = total + {{3{prod[i][32]}}, prod[i]};
  end

  wire               up      = sum[14] & ((|sum[13:0]) | sum[15]);
  wire signed [20:0] rounded = $signed(sum[35:15]) + $signed({20'd0, up});

  always @(posedge clk or posedge reset) begin
    if (reset) begin
      for (i = 0; i < 16; i = i + 1) tap[i] <= 16'sd0;
      for (i = 0; i < 8; i = i + 1) begin
        pair[i] <= 17'sd0;
        prod[i] <= 33'sd0;
      end
      sum      <= 36'sd0;
      v        <= 4'd0;
      dataOut  <= 16'sd0;
      validOut <= 1'b0;
    end else if (clk_enable) begin
      if (validIn) begin
        for (i = 15; i > 0; i = i - 1) tap[i] <= tap[i-1];
        tap[0] <= dataIn;
      end
      for (i = 0; i < 8; i = i + 1) begin
        pair[i] <= tap[i] + tap[15-i];
        prod[i] <= pair[i] * h(i);
      end
      sum      <= total;
      dataOut  <= (rounded > 21'sd32767)  ? 16'sd32767 :
                  (rounded < -21'sd32768) ? -16'sd32768 : rounded[15:0];
      {validOut, v} <= {v, validIn};
    end
  end

endmodule

`default_nettype wire
