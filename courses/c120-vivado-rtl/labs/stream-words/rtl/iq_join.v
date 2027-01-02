// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// iq_join: the two streams of one RF-ADC become one stream of complex samples.
// RFSoC University, 120 module 9. Complete.
//
// A dual ADC tile sends I on one stream and Q on another, SAMPLES of each per beat, oldest
// in the lowest bits. The output is I0 in bits 15:0, Q0 in 31:16, I1 in 47:32 and so on,
// which is the order an RF-DAC stream expects, and the order of int16 pairs in memory.

`default_nettype none

module iq_join #(
  parameter integer SAMPLES = 8
) (
  input  wire [16*SAMPLES-1:0] i_tdata,
  input  wire                  i_tvalid,
  input  wire [16*SAMPLES-1:0] q_tdata,
  input  wire                  q_tvalid,
  output wire [32*SAMPLES-1:0] iq_tdata,
  output wire                  iq_tvalid
);

  genvar k;
  generate
    for (k = 0; k < SAMPLES; k = k + 1) begin : each_sample
      assign iq_tdata[32*k    +: 16] = i_tdata[16*k +: 16];
      assign iq_tdata[32*k+16 +: 16] = q_tdata[16*k +: 16];
    end
  endgenerate

  assign iq_tvalid = i_tvalid & q_tvalid;

endmodule

`default_nettype wire
