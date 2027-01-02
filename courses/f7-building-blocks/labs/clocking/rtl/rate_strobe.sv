// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// rate_strobe: a clock enable that is high for NUM of every DEN clocks, as evenly as possible.
// RFSoC University, F7 module 6.
//
// Your turn. This version divides by a whole number, so it only works when DEN is a multiple of
// NUM. Make phase grow by NUM every clock instead. When it would reach DEN, take DEN away, keep
// what is left over, and raise strobe.
//
//   Use it as the enable of registers that stay on clk. That gives you a slower rate without a
//   second clock: 2 of every 5 clocks at 307.2 MHz is 122.88 million enables a second.
//   NUM must not be larger than DEN. strobe is registered, so it can fan out at full speed.

module rate_strobe #(
    parameter int NUM = 2,
    parameter int DEN = 5
) (
    input  logic clk,
    input  logic rst,    // synchronous
    output logic strobe
);

  // how far into the next enable, in units of 1/DEN; one bit to spare for the sum
  logic [$clog2(DEN):0] phase = '0;

  always_ff @(posedge clk) begin
    strobe <= 1'b0;
    if (rst) phase <= '0;
    else begin
      if (phase == ($clog2(DEN) + 1)'(DEN / NUM - 1)) begin
        phase  <= '0;
        strobe <= 1'b1;
      end else phase <= phase + 1'b1;
    end
  end

endmodule
