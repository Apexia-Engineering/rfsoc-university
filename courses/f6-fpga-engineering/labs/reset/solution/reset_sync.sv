// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// reset_sync: in reset at once, out of reset on a clock edge.
// RFSoC University, F6 module 15 (reference answer).
//
// arst sets every flip-flop in the chain without waiting for a clock. When arst lets
// go, a 0 walks down the chain, so rst falls STAGES clocks later, just after an edge.
// The chain also starts at 1 when the FPGA is configured, so rst is high for the
// first STAGES clocks even if arst never moves.

module reset_sync #(
    parameter int STAGES = 4
) (
    input  logic clk,
    input  logic arst,  // asynchronous, active high
    output logic rst    // high at once, low on a clock edge
);

  (* ASYNC_REG = "TRUE" *) logic [STAGES-1:0] chain;

  initial chain = '1;

  always_ff @(posedge clk or posedge arst)
    if (arst) chain <= '1;
    else chain <= {chain[STAGES-2:0], 1'b0};

  assign rst = chain[STAGES-1];

endmodule
