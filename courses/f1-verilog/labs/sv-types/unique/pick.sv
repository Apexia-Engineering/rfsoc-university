// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// pick: chooses a or b with a one-hot grant. `unique` promises that exactly one grant bit is
// high. `make unique` shows what happens to the promise when grant is 11.

module pick (
    input  logic [1:0] grant,
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);

  always_comb begin
    unique case (1'b1)
      grant[0]: y = a;
      grant[1]: y = b;
    endcase
  end

endmodule
