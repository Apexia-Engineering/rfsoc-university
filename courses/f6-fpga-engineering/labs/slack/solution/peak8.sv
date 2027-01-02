// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// peak8: the largest of eight magnitudes, every clock. RFSoC University, F6 module 8.
// Reference answer: a tree, one comparison deep between registers.
module peak8 (
    input  logic         clk,
    input  logic         rst,        // synchronous, resets the valid bits only
    input  logic         in_valid,
    input  logic [127:0] x,          // eight signed 16-bit samples, lane 0 in the low bits
    output logic         out_valid,
    output logic [ 15:0] peak        // unsigned
);

  logic [15:0] mag[8];
  logic [15:0] four[4];
  logic [15:0] two[2];
  logic [ 3:0] valid_sr;

  function automatic logic [15:0] larger(input logic [15:0] a, input logic [15:0] b);
    larger = (a > b) ? a : b;
  endfunction

  always_ff @(posedge clk) begin
    for (int i = 0; i < 8; i++) mag[i] <= x[16*i+15] ? -x[16*i+:16] : x[16*i+:16];
    for (int i = 0; i < 4; i++) four[i] <= larger(mag[2*i], mag[2*i+1]);
    for (int i = 0; i < 2; i++) two[i] <= larger(four[2*i], four[2*i+1]);
    peak     <= larger(two[0], two[1]);
    valid_sr <= rst ? '0 : {valid_sr[2:0], in_valid};
  end

  assign out_valid = valid_sr[3];

endmodule
