// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// ram_sdp: a simple dual-port RAM. One port writes, the other reads, both on clk.
// RFSoC University, F7 module 3.
//
// Your turn. This file simulates, but it breaks the two rules that make a block RAM: the array is
// cleared by rst, and the read does not wait for a clock edge. Synthesis turns it into 32,768
// flip-flops and a very large multiplexer. Rewrite the process and the read so that it meets the
// description above and fits in one block RAM.
//
//   write   on a clock edge with we = 1, mem[waddr] becomes wdata
//   read    rdata is mem[raddr] as it was before the edge, two clocks later
//           (one clock for the RAM, one for its output register)
//   Nothing resets the contents. They start at zero, which block RAM can do from the bitstream.

module ram_sdp #(
    parameter int WIDTH      = 32,
    parameter int ADDR_WIDTH = 10
) (
    input  logic                  clk,
    input  logic                  rst,    // synchronous: clears rdata only
    input  logic                  we,
    input  logic [ADDR_WIDTH-1:0] waddr,
    input  logic [     WIDTH-1:0] wdata,
    input  logic [ADDR_WIDTH-1:0] raddr,
    output logic [     WIDTH-1:0] rdata
);

  logic [WIDTH-1:0] mem[2**ADDR_WIDTH];
  initial for (int i = 0; i < 2 ** ADDR_WIDTH; i++) mem[i] = '0;

  always_ff @(posedge clk) begin
    if (rst) for (int i = 0; i < 2 ** ADDR_WIDTH; i++) mem[i] <= '0;
    else if (we) mem[waddr] <= wdata;
  end

  assign rdata = mem[raddr];

endmodule
