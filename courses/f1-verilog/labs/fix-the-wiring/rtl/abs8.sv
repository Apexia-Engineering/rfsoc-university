// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// abs8: the size of a signed number without its sign. Given.
// The input -128 gives 128, which needs all 8 bits of the unsigned output.

module abs8 (
    input  logic signed [7:0] x,
    output logic        [7:0] mag
);

  assign mag = (x < 0) ? -x : x;

endmodule
