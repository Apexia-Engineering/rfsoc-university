// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// ap_ctrl_hs: the block-level handshake of a kernel that is not pipelined, with a latency of
// LATENCY clocks. Written by hand from UG1399, Block-Level Control Protocols. It is the shape of
// what Vitis HLS makes, not its output.
module ap_ctrl_hs #(
    parameter int LATENCY = 3
) (
    input  logic ap_clk,
    input  logic ap_rst,
    input  logic ap_start,
    output logic ap_idle,
    output logic ap_done,
    output logic ap_ready
);
  logic [7:0] state;  // 0: waiting, and the first clock of a run; LATENCY: the last clock

  always_ff @(posedge ap_clk) begin
    if (ap_rst) state <= '0;
    else if (state == 0) state <= ap_start ? 8'd1 : 8'd0;
    else if (state == 8'(LATENCY)) state <= '0;
    else state <= state + 8'd1;
  end

  assign ap_idle  = (state == 0) && !ap_start;
  assign ap_done  = (state == 8'(LATENCY));
  assign ap_ready = ap_done;  // not pipelined: the inputs are free when the result is out
endmodule
