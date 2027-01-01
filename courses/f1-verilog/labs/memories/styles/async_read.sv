// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The read is a wire: dout follows addr in the same cycle. Block RAM cannot do that, so the
// array has to become LUTs.

module async_read #(
    parameter int W     = 16,
    parameter int DEPTH = 512,
    localparam int AW   = $clog2(DEPTH)
) (
    input  logic          clk,
    input  logic          we,
    input  logic [AW-1:0] addr,
    input  logic [W-1:0]  din,
    output logic [W-1:0]  dout
);

  logic [W-1:0] mem [0:DEPTH-1];

  always_ff @(posedge clk) if (we) mem[addr] <= din;

  assign dout = mem[addr];

endmodule
