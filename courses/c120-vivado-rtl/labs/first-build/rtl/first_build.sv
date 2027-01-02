// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The smallest design that proves a whole project: the processor's clock and reset reach the logic.
//   led[0]  on and off 0.75 times a second: pl_clk0 runs, at about 100 MHz
//   led[1]  twice as fast as led[0]
//   led[2]  on once the reset is released
//   led[3]  always on: the bitstream is loaded and the pins are right
// It has 27 registers, one for each bit of the counter. Remember that number.
module first_build #(
    parameter int BITS = 27
) (
    input  logic       clk,     // pl_clk0
    input  logic       resetn,  // low means reset
    output logic [3:0] led
);

  logic [BITS-1:0] count = '0;

  always_ff @(posedge clk) begin
    if (!resetn) count <= '0;
    else         count <= count + 1'b1;
  end

  assign led[0] = count[BITS-1];
  assign led[1] = count[BITS-2];
  assign led[2] = resetn;
  assign led[3] = 1'b1;

endmodule
