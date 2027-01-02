// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// pipe_valid: y = 2 * (x + 3), in two registered steps, with a valid bit beside the data.
// RFSoC University, F6 module 4. tools/check_waves.py simulates this file to
// prove the answer to the pipe-valid timing puzzle.
module pipe_valid (
    input  logic       clk,
    input  logic       rst,       // synchronous, resets the valid bits only
    input  logic       in_valid,
    input  logic [3:0] x,
    output logic [4:0] s1,
    output logic       out_valid,
    output logic [5:0] y
);

  logic v1;

  always_ff @(posedge clk) begin
    s1        <= 5'(x) + 5'd3;    // stage 1: add
    y         <= {s1, 1'b0};      // stage 2: times two
    v1        <= in_valid & ~rst;
    out_valid <= v1 & ~rst;
  end

endmodule
