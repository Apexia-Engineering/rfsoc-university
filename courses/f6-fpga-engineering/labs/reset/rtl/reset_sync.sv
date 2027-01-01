// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// reset_sync: in reset at once, out of reset on a clock edge.
// RFSoC University, F6 module 15. Your job.
//
// arst must set every flip-flop in the chain without waiting for a clock. When arst
// lets go, a 0 should walk down the chain, so rst falls STAGES clocks later, just
// after an edge. The chain must also start at 1 when the FPGA is configured.
//
// This starter passes arst straight through.

module reset_sync #(
    parameter int STAGES = 4
) (
    input  logic clk,
    input  logic arst,  // asynchronous, active high
    output logic rst    // high at once, low on a clock edge
);

  (* ASYNC_REG = "TRUE" *) logic [STAGES-1:0] chain;

  always_ff @(posedge clk) chain <= {chain[STAGES-2:0], arst};

  assign rst = arst;

endmodule
