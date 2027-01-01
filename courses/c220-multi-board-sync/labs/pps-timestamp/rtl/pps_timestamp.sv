// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// 220 module 3: give every clock cycle a time of day. `sec` counts PPS edges and `tick` counts
// clocks since the last one. Software loads `sec` for the next edge, never for the one just gone.
module pps_timestamp #(
    parameter int unsigned TICKS = 307_200_000  // clocks in one second, nominal
) (
    input  logic        clk,
    input  logic        rst,
    input  logic        pps_async,   // one pulse per second, unrelated to clk
    input  logic        set_valid,   // high for one clock: at the next PPS, sec becomes set_sec
    input  logic [31:0] set_sec,
    input  logic        start_arm,   // high for one clock: raise start at start_sec and start_tick
    input  logic [31:0] start_sec,
    input  logic [31:0] start_tick,
    output logic [31:0] sec,
    output logic [31:0] tick,
    output logic [31:0] last_count,  // clocks between the last two PPS edges
    output logic        pps_lost,    // no PPS for one and a half seconds
    output logic        start        // high for one clock
);
  logic [2:0] pps_sync;
  logic set_pending;
  logic [31:0] next_sec;
  logic armed;
  logic [31:0] at_sec, at_tick;

  wire pps_edge = pps_sync[1] & ~pps_sync[2];

  always_ff @(posedge clk) begin
    pps_sync <= {pps_sync[1:0], pps_async};

    if (pps_edge) begin
      tick        <= '0;
      last_count  <= tick + 32'd1;
      sec         <= set_pending ? next_sec : sec + 32'd1;
      set_pending <= 1'b0;
      pps_lost    <= 1'b0;
    end else begin
      tick <= tick + 32'd1;
      if (tick == TICKS + TICKS / 2) pps_lost <= 1'b1;
    end
    if (set_valid) begin
      next_sec    <= set_sec;
      set_pending <= 1'b1;
    end

    start <= armed && sec == at_sec && tick == at_tick;
    if (start_arm) begin
      armed   <= 1'b1;
      at_sec  <= start_sec;
      at_tick <= start_tick;
    end else if (armed && sec == at_sec && tick == at_tick) armed <= 1'b0;

    if (rst) begin
      pps_sync <= '0;
      tick <= '0;
      last_count <= '0;
      sec <= '0;
      set_pending <= 1'b0;
      next_sec <= '0;
      pps_lost <= 1'b0;
      armed <= 1'b0;
      at_sec <= '0;
      at_tick <= '0;
      start <= 1'b0;
    end
  end
endmodule
