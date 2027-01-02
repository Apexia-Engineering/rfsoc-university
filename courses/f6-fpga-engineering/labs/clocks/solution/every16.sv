// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// every16: keep one sample out of every 16. RFSoC University, F6 module 5.
// Reference answer: one clock for everything, and an enable once every 16 clocks.
module every16 (
    input  logic       clk,
    input  logic [7:0] d,
    output logic [7:0] q
);

  logic [3:0] count = '0;
  logic       tick = 1'b0;

  always_ff @(posedge clk) begin
    count <= count + 1'b1;
    tick  <= (count == 4'd14);
    if (tick) q <= d;
  end

endmodule
