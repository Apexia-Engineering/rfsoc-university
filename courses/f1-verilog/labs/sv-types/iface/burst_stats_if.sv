// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// burst_stats with an interface port. Two lines of ports became one.

module burst_stats_if (
    beat_if.sink                in,
    input  logic                rst,
    output logic                out_valid,
    output capture_pkg::stats_t out_stats
);

  burst_stats core (
      .clk     (in.clk),
      .rst,
      .in_valid(in.valid),
      .in_beat (in.beat),
      .out_valid,
      .out_stats
  );

endmodule
