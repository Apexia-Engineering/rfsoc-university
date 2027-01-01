// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// level_alarm: raises an alarm once the signal has been larger than limit, in either direction.

`default_nettype none

module level_alarm (
    input  logic              clk,
    input  logic              rst,    // synchronous, active high: clears the peak and the alarm
    input  logic signed [7:0] x,      // signed samples, -128 to 127
    input  logic        [7:0] limit,  // 0 to 255
    output logic        [7:0] peak,   // largest size seen since reset
    output logic              alarm   // high while peak is above limit
);

  logic [7:0] magnitude;

  abs8 u_abs (
      .x  (x),
      .mag(magnitude)
  );

  peak_hold u_peak (
      .clk   (clk),
      .rst   (rst),
      .x     (magnitude),
      .bigger(),           // not needed here. Empty on purpose
      .peak  (peak)
  );

  is_above u_above (
      .a    (peak),
      .b    (limit),
      .above(alarm)
  );

endmodule

`default_nettype wire
