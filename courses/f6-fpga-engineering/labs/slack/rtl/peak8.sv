// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// peak8: the largest of eight magnitudes, every clock. RFSoC University, F6 module 8.
// STARTER: correct, and written as a loop that compares one lane after another.
module peak8 (
    input  logic         clk,
    input  logic         rst,        // synchronous, resets the valid bits only
    input  logic         in_valid,
    input  logic [127:0] x,          // eight signed 16-bit samples, lane 0 in the low bits
    output logic         out_valid,
    output logic [ 15:0] peak        // unsigned
);

  logic [15:0] mag[8];
  logic [15:0] best;
  logic [ 1:0] valid_sr;

  always_comb begin
    best = mag[0];
    for (int i = 1; i < 8; i++) if (mag[i] > best) best = mag[i];
  end

  always_ff @(posedge clk) begin
    for (int i = 0; i < 8; i++) mag[i] <= x[16*i+15] ? -x[16*i+:16] : x[16*i+:16];
    peak     <= best;
    valid_sr <= rst ? '0 : {valid_sr[0], in_valid};
  end

  assign out_valid = valid_sr[1];

endmodule
