// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A small RAM with an asynchronous read: the code that asks for distributed RAM.
// RFSoC University, F7 module 4, for `make report`.

module small_ram #(
    parameter int WIDTH      = 32,
    parameter int ADDR_WIDTH = 5
) (
    input  logic                  clk,
    input  logic                  we,
    input  logic [ADDR_WIDTH-1:0] waddr,
    input  logic [     WIDTH-1:0] wdata,
    input  logic [ADDR_WIDTH-1:0] raddr,
    output logic [     WIDTH-1:0] rdata
);

  logic [WIDTH-1:0] mem[2**ADDR_WIDTH];

  always_ff @(posedge clk) if (we) mem[waddr] <= wdata;

  assign rdata = mem[raddr];

endmodule
