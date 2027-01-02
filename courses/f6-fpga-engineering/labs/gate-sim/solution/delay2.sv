// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// delay2: q is d, two clocks later.
// RFSoC University, F6 module 3. Reference answer: nonblocking assignments.
module delay2 (
    input  logic       clk,
    input  logic [7:0] d,
    output logic [7:0] q
);

  logic [7:0] mid;

  always_ff @(posedge clk) mid <= d;
  always_ff @(posedge clk) q <= mid;

endmodule
