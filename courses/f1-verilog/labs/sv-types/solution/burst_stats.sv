// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// burst_stats: watches beats go by, and reports on each burst when its last beat arrives.
//
// The specification:
//   - a beat counts only in a clock with in_valid high
//   - after the edge that takes a beat with last = 1, out_valid is high for one clock and
//     out_stats holds: the channel of the burst, whether any of its samples was out of range,
//     how many samples it had, and the largest size of a sample
//   - the next beat starts a new burst, and nothing of the old one may leak into it
//   - bursts have 1 to 1023 samples, all of one channel
//   - rst forgets an unfinished burst

module burst_stats (
    input  logic                clk,
    input  logic                rst,
    input  logic                in_valid,
    input  capture_pkg::beat_t  in_beat,
    output logic                out_valid,
    output capture_pkg::stats_t out_stats
);

  capture_pkg::stats_t so_far;  // the burst up to the beat before this one
  capture_pkg::stats_t now;     // the same with this beat included

  logic [capture_pkg::SAMPLE_W-1:0] size;

  assign size = capture_pkg::size_of(in_beat.sample);

  always_comb begin
    now           = so_far;
    now.channel   = in_beat.channel;
    now.overrange = so_far.overrange | in_beat.overrange;
    now.count     = so_far.count + 1'b1;
    if (size > so_far.peak) now.peak = size;
  end

  always_ff @(posedge clk) begin
    out_valid <= 1'b0;
    if (rst) begin
      so_far <= '0;
    end else if (in_valid) begin
      if (in_beat.last) begin
        out_valid <= 1'b1;
        out_stats <= now;
        so_far    <= '0;
      end else begin
        so_far <= now;
      end
    end
  end

endmodule
