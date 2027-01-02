// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// every16: keep one sample out of every 16. RFSoC University, F6 module 5.
// STARTER: it works in simulation, and it makes a second clock out of logic.
module every16 (
    input  logic       clk,
    input  logic [7:0] d,
    output logic [7:0] q
);

  logic [3:0] count = '0;
  logic       slow_clk = 1'b0;

  always_ff @(posedge clk) begin
    count    <= count + 1'b1;
    slow_clk <= count[3];
  end

  always_ff @(posedge slow_clk) q <= d;

endmodule
