// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Simple dual-port RAM: one write port, one read port, one clock. rdata follows
// raddr by two clocks; the second register sits inside the block RAM and is
// what lets it run fast. Never read and write the same address in one clock.
// The tool picks the kind of RAM: small ones become LUT RAM, large ones block RAM.

`default_nettype none

module sdp_ram #(
  parameter int DEPTH = 1024,
  parameter int WIDTH = 48
) (
  input  wire logic                     clk,
  input  wire logic                     we,
  input  wire logic [$clog2(DEPTH)-1:0] waddr,
  input  wire logic [WIDTH-1:0]         wdata,
  input  wire logic [$clog2(DEPTH)-1:0] raddr,
  output logic [WIDTH-1:0]              rdata
);

  logic [WIDTH-1:0] mem [0:DEPTH-1];
  logic [WIDTH-1:0] rdata_q;

  always_ff @(posedge clk) begin
    if (we) mem[waddr] <= wdata;
    rdata_q <= mem[raddr];
    rdata   <= rdata_q;
  end

endmodule

`default_nettype wire
