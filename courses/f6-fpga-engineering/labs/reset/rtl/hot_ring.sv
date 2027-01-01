// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// hot_ring: a one-hot state machine at its simplest, one 1 going round four flip-flops.
// RFSoC University, F6 module 15. Given.
//
// The reset reaches the four flip-flops at slightly different times, as it does on a
// routed net. If a clock edge falls in between, some flip-flops are already running
// and some are still held, and the 1 can vanish for good.

module hot_ring #(
    parameter int SKEW_PS = 0  // simulation only: last arrival minus first
) (
    input  logic       clk,
    input  logic       arst,
    output logic       rst,    // what reset_sync gave us
    output logic [3:0] state
);

  logic [3:0] rst_at;

  reset_sync sync (.clk(clk), .arst(arst), .rst(rst));
  skewed_bus #(.WIDTH(4), .SKEW_PS(SKEW_PS)) net (.d({4{rst}}), .q(rst_at));

  for (genvar i = 0; i < 4; i++) begin : gen_ff
    logic q;
    always_ff @(posedge clk or posedge rst_at[i])
      if (rst_at[i]) q <= (i == 0);  // the first one resets to 1, the others to 0
      else q <= state[(i+3)%4];
    assign state[i] = q;
  end

endmodule
