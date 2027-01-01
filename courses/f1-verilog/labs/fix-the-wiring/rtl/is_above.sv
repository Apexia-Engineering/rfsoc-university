// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// is_above: high when a is larger than b. Given.

module is_above (
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic       above
);

  assign above = a > b;

endmodule
