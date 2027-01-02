// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The same pipeline with the reset where it is needed: valid in one process, data in
// another. RFSoC University, F6 module 15.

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
    if (rst) valid <= '0;
    else valid <= {valid[1:0], in_valid};

  always_ff @(posedge clk) data <= {data[1:0], in_data};

  assign out_valid = valid[2];
  assign out_data  = data[2];

endmodule
