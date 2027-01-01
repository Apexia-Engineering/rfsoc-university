// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// peak_n: the largest of N levels, once every four clocks, above a threshold
// that software sets from another clock. RFSoC University, F6 module 13. Given.
//
// It has one path of each kind the module talks about:
//   level_reg  -> peak_reg     N - 1 compares in a row, used only every fourth clock
//   total_reg  -> total_reg    an ordinary path that must make it in one clock
//   limit_held -> limit_reg    a word that crosses clocks while it stands still
//   go_ctl     -> go_sync_reg  one bit that crosses clocks through a synchronizer

module peak_n #(
    parameter int N = 8
) (
    input  logic             clk,      // 307.2 MHz
    input  logic [N-1:0][11:0] level_in,
    output logic [11:0]      peak,
    output logic             above,
    output logic [31:0]      total,
    input  logic             ctl_clk,  // 100 MHz, unrelated
    input  logic [11:0]      limit_in,
    input  logic             go_in     // flips once per new limit, after limit_in is steady
);

  // ------------------------------------------------------------- control clock
  logic [11:0] limit_held;
  logic go_ctl;

  always_ff @(posedge ctl_clk) begin
    go_ctl <= go_in;
    if (go_in != go_ctl) limit_held <= limit_in;
  end

  // -------------------------------------------------------------- sample clock
  logic [N-1:0][11:0] level;
  logic [1:0] phase;
  logic tick;
  logic [11:0] best, limit;
  (* ASYNC_REG = "TRUE" *) logic [1:0] go_sync;
  logic go_seen;

  initial phase = '0;
  assign tick = (phase == 2'd3);

  always_comb begin
    best = level[0];
    for (int i = 1; i < N; i++) if (level[i] > best) best = level[i];
  end

  always_ff @(posedge clk) begin
    phase <= phase + 1'b1;
    if (tick) begin  // level and peak both move only here, so the compares have four clocks
      level <= level_in;
      peak  <= best;
    end
    total   <= total + 32'(peak);
    above   <= peak > limit;
    go_sync <= {go_sync[0], go_ctl};
    go_seen <= go_sync[1];
    if (go_sync[1] != go_seen) limit <= limit_held;
  end

endmodule
