// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// avg2: the average of two signed samples, rounded down (towards minus infinity).
//   avg2(5, 2) = 3      avg2(-5, -2) = -4      avg2(100, 100) = 100

module avg2 (
    input  logic signed [7:0] a,
    input  logic signed [7:0] b,
    output logic signed [7:0] y
);

  logic signed [8:0] sum;  // -256 to 254 needs 9 bits

  assign sum = 9'(a) + 9'(b);  // both are widened first, and keep their signs
  assign y   = 8'(sum >>> 1);  // half of it always fits in 8 bits

endmodule
