// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// sample_buffer: a capture memory. One side writes samples, the other side reads them back.
//
// The specification:
//   - at a rising edge with we high, wdata is stored at waddr
//   - rdata shows the word at raddr exactly one clock after raddr was applied
//   - a read of the address being written at the same edge returns the old word
//   - reset does not exist: the contents are unknown until they are written
//   - at DEPTH = 1024 and W = 16 it must fit in half a block RAM and no flip-flops
//
// TODO: this version stores and returns samples, and it is the wrong circuit. Run `make map` to
// see what it costs, then change the read so the array can live in block RAM.

module sample_buffer #(
    parameter int W     = 16,
    parameter int DEPTH = 1024,
    localparam int AW   = $clog2(DEPTH)
) (
    input  logic          clk,
    input  logic          we,
    input  logic [AW-1:0] waddr,
    input  logic [W-1:0]  wdata,
    input  logic [AW-1:0] raddr,
    output logic [W-1:0]  rdata
);

  logic [W-1:0] mem [0:DEPTH-1];

  always_ff @(posedge clk) if (we) mem[waddr] <= wdata;

  assign rdata = mem[raddr];

endmodule
