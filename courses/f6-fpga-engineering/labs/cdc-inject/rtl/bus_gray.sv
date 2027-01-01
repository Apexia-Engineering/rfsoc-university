// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// bus_gray: a counter crosses to another clock in Gray code.
// RFSoC University, F6 module 9. Your job: two lines, marked below.

module bus_gray #(
    parameter int WIDTH = 8,
    parameter int WINDOW_PS = 0
) (
    input  logic             src_clk,
    input  logic             dst_clk,
    output logic [WIDTH-1:0] src_count,
    output logic [WIDTH-1:0] dst_count
);

  logic [WIDTH-1:0] next;
  logic [WIDTH-1:0] gray;      // registered in src_clk: this is what crosses
  logic [WIDTH-1:0] gray_dst;

  assign next = src_count + 1'b1;

  initial src_count = '0;
  initial gray = '0;
  always_ff @(posedge src_clk) begin
    src_count <= next;
    gray      <= next;  // 1. Gray-code it
  end

  sync_bits #(
      .WIDTH    (WIDTH),
      .WINDOW_PS(WINDOW_PS)
  ) sync (
      .clk(dst_clk),
      .d  (gray),
      .q  (gray_dst)
  );

  // Gray to binary: each bit is the XOR of all Gray bits at or above it.
  for (genvar i = 0; i < WIDTH; i++) begin : gen_decode
    assign dst_count[i] = gray_dst[i];  // 2. decode it
  end

endmodule
