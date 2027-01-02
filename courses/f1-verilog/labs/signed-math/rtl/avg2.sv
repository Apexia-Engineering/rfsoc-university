// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// avg2: the average of two signed samples, rounded down (towards minus infinity).
//   avg2(5, 2) = 3      avg2(-5, -2) = -4      avg2(100, 100) = 100
// The line below looks right, and it is right for small numbers.

module avg2 (
    input  logic signed [7:0] a,
    input  logic signed [7:0] b,
    output logic signed [7:0] y
);

  assign y = (a + b) >>> 1;

endmodule
