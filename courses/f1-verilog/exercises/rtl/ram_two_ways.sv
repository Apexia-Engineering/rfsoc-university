// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// ram_two_ways: one write port and one read port, written twice. The two differ only in where
// the read register sits. tools/check_waves.py simulates this file to prove the answer to the
// read-during-write timing puzzle of F1 module 7.

module ram_two_ways #(
    parameter int W     = 8,
    parameter int DEPTH = 4,
    localparam int AW   = $clog2(DEPTH)
) (
    input  logic          clk,
    input  logic          we,
    input  logic [AW-1:0] waddr,
    input  logic [W-1:0]  wdata,
    input  logic [AW-1:0] raddr,
    output logic [W-1:0]  rd_a,
    output logic [W-1:0]  rd_b
);

  logic [W-1:0]  mem [0:DEPTH-1];
  logic [AW-1:0] raddr_q;

  always_ff @(posedge clk) begin
    if (we) mem[waddr] <= wdata;
    rd_a    <= mem[raddr];  // A: register the data
    raddr_q <= raddr;       // B: register the address
  end

  assign rd_b = mem[raddr_q];

endmodule
