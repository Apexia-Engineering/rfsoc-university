// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// both: an AND gate, described badly on purpose. The list after the @ says "run this only when
// a changes", so the simulator ignores changes of b. Synthesis ignores the list and builds an AND
// gate. `make mismatch` simulates this file and the gates Yosys made from it, side by side.

module both (
    input  wire a,
    input  wire b,
    output reg  y
);

  always @(a) y = a & b;

endmodule
