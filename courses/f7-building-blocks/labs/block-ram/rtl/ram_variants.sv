// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Memories that look alike and cost very different amounts. RFSoC University, F7 module 3, for
// `make report`. Each holds 2**ADDR_WIDTH words of WIDTH bits.

// One write port and two read ports at different addresses. A block RAM has two ports in all, so the
// contents have to be stored twice.
module ram_two_reads #(
    parameter int WIDTH      = 32,
    parameter int ADDR_WIDTH = 10
) (
    input  logic                  clk,
    input  logic                  we,
    input  logic [ADDR_WIDTH-1:0] waddr,
    input  logic [     WIDTH-1:0] wdata,
    input  logic [ADDR_WIDTH-1:0] raddr_a,
    input  logic [ADDR_WIDTH-1:0] raddr_b,
    output logic [     WIDTH-1:0] rdata_a,
    output logic [     WIDTH-1:0] rdata_b
);
  logic [WIDTH-1:0] mem[2**ADDR_WIDTH];
  always_ff @(posedge clk) begin
    if (we) mem[waddr] <= wdata;
    rdata_a <= mem[raddr_a];
    rdata_b <= mem[raddr_b];
  end
endmodule

// A read that does not wait for the clock. Block RAM cannot do that, so this lands in LUTs.
module ram_async_read #(
    parameter int WIDTH      = 32,
    parameter int ADDR_WIDTH = 10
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

// A synchronous read, and a reset that clears every word. Block RAM cannot do that either, and
// neither can distributed RAM, so this lands in flip-flops.
module ram_cleared #(
    parameter int WIDTH      = 32,
    parameter int ADDR_WIDTH = 10
) (
    input  logic                  clk,
    input  logic                  rst,
    input  logic                  we,
    input  logic [ADDR_WIDTH-1:0] waddr,
    input  logic [     WIDTH-1:0] wdata,
    input  logic [ADDR_WIDTH-1:0] raddr,
    output logic [     WIDTH-1:0] rdata
);
  logic [WIDTH-1:0] mem[2**ADDR_WIDTH];
  always_ff @(posedge clk) begin
    if (rst) for (int i = 0; i < 2 ** ADDR_WIDTH; i++) mem[i] <= '0;
    else if (we) mem[waddr] <= wdata;
    rdata <= mem[raddr];
  end
endmodule
