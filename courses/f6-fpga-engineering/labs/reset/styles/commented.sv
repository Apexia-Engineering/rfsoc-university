// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The same pipeline after somebody "removed the reset from the data". WRONG ON PURPOSE.
// RFSoC University, F6 module 15.

module pipe (
    input  logic        clk,
    input  logic        rst,
    input  logic        in_valid,
    input  logic [15:0] in_data,
    output logic        out_valid,
    output logic [15:0] out_data
);

  logic [2:0] valid;
  logic [2:0][15:0] data;

  always_ff @(posedge clk)
    if (rst) begin
      valid <= '0;
      // data  <= '0;      no reset needed for data
    end else begin
      valid <= {valid[1:0], in_valid};
      data  <= {data[1:0], in_data};
    end

  assign out_valid = valid[2];
  assign out_data  = data[2];

endmodule
