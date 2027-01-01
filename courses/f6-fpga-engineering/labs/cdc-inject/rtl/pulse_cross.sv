// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// pulse_cross: every one-cycle src_pulse becomes one one-cycle dst_pulse,
// whichever clock is faster. RFSoC University, F6 module 9. Your job.
//
// This starter sends the pulse straight into a synchronizer and looks for its
// rising edge. Run the tests and count what goes missing.

module pulse_cross #(
    parameter int WINDOW_PS = 0
) (
    input  logic src_clk,
    input  logic src_pulse,
    input  logic dst_clk,
    output logic dst_pulse
);

  logic held, seen, seen_d;

  initial held = 1'b0;
  initial seen_d = 1'b0;

  always_ff @(posedge src_clk) held <= src_pulse;

  sync_bits #(
      .WINDOW_PS(WINDOW_PS)
  ) sync (
      .clk(dst_clk),
      .d  (held),
      .q  (seen)
  );

  always_ff @(posedge dst_clk) seen_d <= seen;

  assign dst_pulse = seen & ~seen_d;

endmodule
