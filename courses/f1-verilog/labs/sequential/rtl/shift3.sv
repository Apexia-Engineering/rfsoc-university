// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// shift3: delays d by three clocks, with three flip-flops in a row.
// The author used the wrong kind of assignment. It compiles, and it delays by one clock only.

module shift3 (
    input  logic clk,
    input  logic rst,  // synchronous, active high
    input  logic d,
    output logic q
);

  logic s1, s2;

  always_ff @(posedge clk) begin
    if (rst) begin
      s1 = 1'b0;
      s2 = 1'b0;
      q  = 1'b0;
    end else begin
      s1 = d;
      s2 = s1;
      q  = s2;
    end
  end

endmodule
