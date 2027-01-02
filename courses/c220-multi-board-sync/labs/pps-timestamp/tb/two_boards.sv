// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Two boards, each with its own clock, PPS cable and software. A simulated second is only 3072
// clocks long, so that a test can run through many of them.
module two_boards (
    input  logic        clk_a,
    input  logic        clk_b,
    input  logic        rst,
    input  logic        pps_a,
    input  logic        pps_b,
    input  logic        set_valid_a,
    input  logic        set_valid_b,
    input  logic [31:0] set_sec_a,
    input  logic [31:0] set_sec_b,
    input  logic        start_arm_a,
    input  logic        start_arm_b,
    input  logic [31:0] start_sec_a,
    input  logic [31:0] start_sec_b,
    input  logic [31:0] start_tick_a,
    input  logic [31:0] start_tick_b,
    output logic [31:0] sec_a,
    output logic [31:0] sec_b,
    output logic [31:0] tick_a,
    output logic [31:0] tick_b,
    output logic [31:0] last_count_a,
    output logic [31:0] last_count_b,
    output logic        pps_lost_a,
    output logic        pps_lost_b,
    output logic        start_a,
    output logic        start_b
);
  pps_timestamp #(
      .TICKS(3072)
  ) board_a (
      .clk(clk_a),
      .rst(rst),
      .pps_async(pps_a),
      .set_valid(set_valid_a),
      .set_sec(set_sec_a),
      .start_arm(start_arm_a),
      .start_sec(start_sec_a),
      .start_tick(start_tick_a),
      .sec(sec_a),
      .tick(tick_a),
      .last_count(last_count_a),
      .pps_lost(pps_lost_a),
      .start(start_a)
  );
  pps_timestamp #(
      .TICKS(3072)
  ) board_b (
      .clk(clk_b),
      .rst(rst),
      .pps_async(pps_b),
      .set_valid(set_valid_b),
      .set_sec(set_sec_b),
      .start_arm(start_arm_b),
      .start_sec(start_sec_b),
      .start_tick(start_tick_b),
      .sec(sec_b),
      .tick(tick_b),
      .last_count(last_count_b),
      .pps_lost(pps_lost_b),
      .start(start_b)
  );
endmodule
