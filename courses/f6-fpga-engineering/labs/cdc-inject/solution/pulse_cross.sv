// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// pulse_cross: every one-cycle src_pulse becomes one one-cycle dst_pulse,
// whichever clock is faster. RFSoC University, F6 module 9 (reference answer).
//
// The pulse flips a level, the level crosses, and an edge detector on the far
// side turns each flip back into a pulse. Leave at least two dst_clk periods
// plus one src_clk period between source pulses.

module pulse_cross #(
    parameter int WINDOW_PS = 0
) (
    input  logic src_clk,
    input  logic src_pulse,
    input  logic dst_clk,
    output logic dst_pulse
);

  logic toggle, seen, seen_d;

  initial toggle = 1'b0;
  initial seen_d = 1'b0;

  always_ff @(posedge src_clk) if (src_pulse) toggle <= ~toggle;

  sync_bits #(
      .WINDOW_PS(WINDOW_PS)
  ) sync (
      .clk(dst_clk),
      .d  (toggle),
      .q  (seen)
  );

  always_ff @(posedge dst_clk) seen_d <= seen;

  assign dst_pulse = seen ^ seen_d;

endmodule
