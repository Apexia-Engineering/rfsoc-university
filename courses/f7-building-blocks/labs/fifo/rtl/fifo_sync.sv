// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fifo_sync: a queue of 2 ** ADDR_WIDTH words on one clock, first word falls through.
// RFSoC University, F7 module 7.
//
// Your turn: work out used, full and empty from the two pointers. As it stands the queue says it
// is never full and never empty, so it overwrites words nobody has read and repeats old ones.
//
//   write   din goes in on a clock edge with wr_en = 1 and full = 0
//   read    dout shows the oldest word whenever empty = 0; an edge with rd_en = 1 drops it
//   A write while full and a read while empty are ignored. level is how many words are inside.

module fifo_sync #(
    parameter int WIDTH      = 32,
    parameter int ADDR_WIDTH = 5
) (
    input  logic                clk,
    input  logic                rst,    // synchronous: empties the queue
    input  logic                wr_en,
    input  logic [   WIDTH-1:0] din,
    output logic                full,
    input  logic                rd_en,
    output logic [   WIDTH-1:0] dout,
    output logic                empty,
    output logic [ADDR_WIDTH:0] level
);

  logic [WIDTH-1:0] mem[2**ADDR_WIDTH];

  // The pointers count every word ever written and read. The bottom ADDR_WIDTH bits are the
  // address; the extra top bit tells a full queue from an empty one.
  logic [ADDR_WIDTH:0] wptr = '0, rptr = '0;

  // your turn
  assign level = '0;
  assign full  = 1'b0;
  assign empty = 1'b0;

  always_ff @(posedge clk) begin
    if (wr_en && !full) begin
      mem[wptr[ADDR_WIDTH-1:0]] <= din;
      wptr                      <= wptr + 1'b1;
    end
    if (rd_en && !empty) rptr <= rptr + 1'b1;
    if (rst) begin
      wptr <= '0;
      rptr <= '0;
    end
  end

  assign dout = mem[rptr[ADDR_WIDTH-1:0]];

endmodule
