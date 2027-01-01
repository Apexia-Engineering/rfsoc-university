// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The reference burst_stats again, with no package and no struct. It is the same circuit:
// `make compare` synthesizes both.

module burst_stats_flat (
    input  logic               clk,
    input  logic               rst,
    input  logic               in_valid,
    input  logic               in_last,
    input  logic               in_overrange,
    input  logic        [1:0]  in_channel,
    input  logic signed [15:0] in_sample,
    output logic               out_valid,
    output logic        [1:0]  out_channel,
    output logic               out_overrange,
    output logic        [9:0]  out_count,
    output logic        [15:0] out_peak
);

  logic        so_far_overrange, now_overrange;
  logic [9:0]  so_far_count, now_count;
  logic [15:0] so_far_peak, now_peak;
  logic [15:0] size;

  assign size          = (in_sample < 0) ? 16'(-in_sample) : 16'(in_sample);
  assign now_overrange = so_far_overrange | in_overrange;
  assign now_count     = so_far_count + 1'b1;
  assign now_peak      = (size > so_far_peak) ? size : so_far_peak;

  always_ff @(posedge clk) begin
    out_valid <= 1'b0;
    if (rst) begin
      so_far_overrange <= 1'b0;
      so_far_count     <= '0;
      so_far_peak      <= '0;
    end else if (in_valid) begin
      if (in_last) begin
        out_valid        <= 1'b1;
        out_channel      <= in_channel;
        out_overrange    <= now_overrange;
        out_count        <= now_count;
        out_peak         <= now_peak;
        so_far_overrange <= 1'b0;
        so_far_count     <= '0;
        so_far_peak      <= '0;
      end else begin
        so_far_overrange <= now_overrange;
        so_far_count     <= now_count;
        so_far_peak      <= now_peak;
      end
    end
  end

endmodule
