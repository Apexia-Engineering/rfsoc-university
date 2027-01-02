// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// sync_bits: WIDTH separate synchronizers of STAGES flip-flops each.
// RFSoC University, F6 module 9. Given.
//
// Safe for one bit, for bits that have nothing to do with each other, and for
// a Gray-coded count. Not safe for any other bus: module 9 shows why.

module sync_bits #(
    parameter int WIDTH = 1,
    parameter int STAGES = 2,
    parameter int WINDOW_PS = 0,
    parameter int SEED = 1
) (
    input  logic             clk,
    input  logic [WIDTH-1:0] d,
    output logic [WIDTH-1:0] q
);

  (* ASYNC_REG = "TRUE" *) logic [WIDTH-1:0] stage[2:STAGES];
  logic [WIDTH-1:0] first_q;

  // Synthesis sees an ordinary flip-flop here; put ASYNC_REG on it too.
  (* ASYNC_REG = "TRUE" *)
  meta_ff #(
      .WIDTH    (WIDTH),
      .WINDOW_PS(WINDOW_PS),
      .SEED     (SEED)
  ) first (
      .clk(clk),
      .d  (d),
      .q  (first_q)
  );

  for (genvar k = 2; k <= STAGES; k++) begin : gen_stage
    initial stage[k] = '0;
    always_ff @(posedge clk) stage[k] <= (k == 2) ? first_q : stage[k-1];
  end

  assign q = stage[STAGES];

endmodule
