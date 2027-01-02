// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Two boards, each with its own clock, SYSREF and trigger cable. The testbench drives the cables.
module two_boards (
    input  logic       clk_a,
    input  logic       clk_b,
    input  logic       rst,
    input  logic       sysref_a,
    input  logic       sysref_b,
    input  logic       trig_a,
    input  logic       trig_b,
    output logic       start_a,
    output logic       start_b,
    output logic [7:0] waited_a,
    output logic [7:0] waited_b
);
  sysref_trigger board_a (
      .clk(clk_a),
      .rst(rst),
      .sysref(sysref_a),
      .trig_async(trig_a),
      .start(start_a),
      .waited(waited_a)
  );
  sysref_trigger board_b (
      .clk(clk_b),
      .rst(rst),
      .sysref(sysref_b),
      .trig_async(trig_b),
      .start(start_b),
      .waited(waited_b)
  );
endmodule
