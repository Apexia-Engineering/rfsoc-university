// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The second half of convergent rounding (round half to even), no registers.
// Give it value + 2^(SHIFT-1), an addition the caller does in an earlier clock,
// usually inside the DSP slice. It drops SHIFT bits; if they are all zero the
// value was exactly halfway, and clearing the last kept bit makes it even.
//
// Why bother: plain "add half and drop" rounds every tie up, which adds a small
// constant to the data. An FFT turns a constant into a line at bin 0.

`default_nettype none

module round_even #(
  parameter int IN_W  = 44,
  parameter int SHIFT = 17,
  parameter int OUT_W = 24
) (
  input  wire logic signed [IN_W-1:0]  plus_half,
  output logic signed [OUT_W-1:0]      rounded
);

  logic tie;
  assign tie     = (plus_half[SHIFT-1:0] == '0);
  assign rounded = {plus_half[SHIFT+OUT_W-1:SHIFT+1], plus_half[SHIFT] & ~tie};

  // The bits above OUT_W only repeat the sign: the formats are chosen so nothing overflows.
  logic unused;
  assign unused = ^plus_half[IN_W-1:SHIFT+OUT_W-1];

endmodule

`default_nettype wire
