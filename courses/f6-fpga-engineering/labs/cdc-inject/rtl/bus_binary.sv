// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// bus_binary: a counter crosses to another clock as a plain binary bus.
// RFSoC University, F6 module 9. Given, and wrong on purpose.

module bus_binary #(
    parameter int WIDTH = 8,
    parameter int WINDOW_PS = 0
) (
    input  logic             src_clk,
    input  logic             dst_clk,
    output logic [WIDTH-1:0] src_count,
    output logic [WIDTH-1:0] dst_count
);

  initial src_count = '0;
  always_ff @(posedge src_clk) src_count <= src_count + 1'b1;

  sync_bits #(
      .WIDTH    (WIDTH),
      .WINDOW_PS(WINDOW_PS)
  ) sync (
      .clk(dst_clk),
      .d  (src_count),
      .q  (dst_count)
  );

endmodule
