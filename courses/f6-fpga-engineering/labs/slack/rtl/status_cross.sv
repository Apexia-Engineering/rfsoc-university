// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// status_cross: an overload flag from the 307.2 MHz sample clock, counted in the
// 100 MHz register clock. RFSoC University, F6 module 8. The two-register
// synchronizer is correct; what is missing is in the constraints file.
module status_cross (
    input  logic        clk_rf,    // 307.2 MHz
    input  logic        clk_reg,   // 100 MHz, unrelated
    input  logic [15:0] x,         // magnitude, clk_rf
    output logic [15:0] events     // clk_reg
);

  logic over = 1'b0;
  logic over_prev = 1'b0;
  logic [5:0] hold = '0;
  (* ASYNC_REG = "TRUE" *)logic [1:0] sync = '0;

  // Stretch the flag so that the slower clock cannot miss it.
  always_ff @(posedge clk_rf) begin
    if (x > 16'd30000) hold <= '1;
    else if (hold != 0) hold <= hold - 1'b1;
    over <= (hold != 0);
  end

  initial events = '0;
  always_ff @(posedge clk_reg) begin
    sync      <= {sync[0], over};
    over_prev <= sync[1];
    if (sync[1] && !over_prev) events <= events + 1'b1;
  end

endmodule
