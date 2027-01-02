// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Averages 2^k power spectra in a RAM of N 64-bit words, and finds the largest bin.
//
// Every power is shifted left by 16 - k before it is added. After 2^k frames the
// sum has grown by 2^k, so the word holds the mean power times 2^16, unsigned
// Q48.16, whatever k was. No bit is ever dropped: 48 + 16 = 64.
//
// The first frame of a run is written without adding, so the RAM never needs
// clearing. Bins arrive in bit-reversed order and each goes to its own address,
// so the RAM ends up in natural order, bin 0 first.
//
// The RAM's one read port belongs to the averager while busy is high, and to
// AXI4-Lite the rest of the time.

`default_nettype none

module averager #(
  parameter int N = 4096
) (
  input  wire logic        clk,
  input  wire logic        rst,

  input  wire logic [4:0]  run_log2,                 // k, 0 to 16, steady during a run
  input  wire logic        busy,
  input  wire logic        run_start,

  input  wire logic        in_valid,
  input  wire logic        in_sof,
  input  wire logic [47:0] in_power,

  output logic             run_done,                 // one clock, after the last write
  output logic [16:0]      frames,
  output logic [15:0]      peak_bin,

  input  wire logic [15:0] rd_bin,
  output logic [63:0]      rd_data                   // two clocks after rd_bin
);

  localparam int AW = $clog2(N);

  function automatic logic [AW-1:0] reverse(input logic [AW-1:0] x);
    for (int i = 0; i < AW; i++) reverse[i] = x[AW-1-i];
  endfunction

  // ---------------------------------------------- clock 1: where are we in the run?
  // `running` opens at the first in_sof after a start and closes after the last
  // bin of the last frame. Whatever else comes out of the FFT, such as the zeros
  // that flush it, finds running low and is ignored.
  logic          running;
  logic [AW-1:0] place1;                             // 0 to N-1 in order of arrival
  logic [16:0]   frame_no, last_frame;
  logic          v1;
  logic [47:0]   p1;
  logic          first1, last1, end1;

  assign first1 = (frame_no == '0);
  assign last1  = (frame_no == last_frame);
  assign end1   = (place1 == '1);

  always_ff @(posedge clk) begin
    last_frame <= (17'd1 << run_log2) - 17'd1;
    p1 <= in_power;
    v1 <= 1'b0;
    if (in_valid) begin
      if (!running) begin
        running  <= in_sof;
        v1       <= in_sof;
        place1   <= '0;
        frame_no <= '0;
      end else if (end1 && last1) begin
        running  <= 1'b0;
      end else begin
        v1       <= 1'b1;
        place1   <= place1 + 1'b1;
        if (end1) frame_no <= frame_no + 17'd1;
      end
    end
    if (rst || run_start) begin
      running <= 1'b0;
      v1      <= 1'b0;
    end
  end

  // ------- clocks 2 and 3: shift left by 16 - k in two steps, while the RAM reads
  logic          v2, v3, v4, first2, first3, last2, last3, last4, end2, end3, end4;
  logic [AW-1:0] bin1, bin2, bin3, bin4;
  logic [4:0]    shift;
  logic [63:0]   p2, p3, old3, sum4;

  assign bin1 = reverse(place1);

  always_ff @(posedge clk) begin
    shift <= 5'd16 - run_log2;
    p2    <= {16'b0, p1} << {shift[4:2], 2'b00};
    p3    <= p2 << shift[1:0];
    {bin4, bin3, bin2}    <= {bin3, bin2, bin1};
    {first3, first2}      <= {first2, first1};
    {last4, last3, last2} <= {last3, last2, last1};
    {end4, end3, end2}    <= {end3, end2, end1};
    {v4, v3, v2}          <= {v3, v2, v1};
    if (rst) {v4, v3, v2} <= '0;
  end

  sdp_ram #(.DEPTH(N), .WIDTH(64)) u_ram (
    .clk(clk), .we(v4), .waddr(bin4), .wdata(sum4),
    .raddr(busy ? bin1 : rd_bin[AW-1:0]), .rdata(old3)
  );
  assign rd_data = old3;

  // ------------------------------------------- clock 4: add. Clock 5: write back
  always_ff @(posedge clk) sum4 <= (first3 ? 64'd0 : old3) + p3;

  // ----------- clock 5: the largest word written in this run. Words only grow from
  // frame to frame, so the largest one ever written is the largest of the last frame.
  // Comparing {value, ~bin} gives a tie to the lower bin number.
  logic [63:0]   best;
  logic [AW-1:0] best_bin;
  logic          finished;

  always_ff @(posedge clk) begin
    finished <= v4 & end4 & last4;
    if (v4 && {sum4, ~bin4} > {best, ~best_bin}) begin
      best     <= sum4;
      best_bin <= bin4;
    end
    if (v4 & end4) frames <= frames + 17'd1;
    if (rst || run_start) begin
      best     <= '0;
      best_bin <= '0;
      frames   <= '0;
      finished <= 1'b0;
    end

    // clock 6
    run_done <= finished & ~rst;
    if (finished) peak_bin <= 16'(best_bin);
    if (rst)      peak_bin <= '0;
  end

  generate
    if (AW < 16) begin : g_unused
      logic unused;
      assign unused = ^rd_bin[15:AW];
    end
  endgenerate

endmodule

`default_nettype wire
