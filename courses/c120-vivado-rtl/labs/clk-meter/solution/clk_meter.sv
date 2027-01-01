// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Measures a clock against another clock. Counts how many rising edges of meas_clk fit into GATE
// clocks of ref_clk, over and over, and shows the latest count to logic on a third clock, bus_clk.
//
//   frequency of meas_clk = edges / GATE x frequency of ref_clk
//
// `updates` goes up by one with every new count. If it stands still, one of the clocks is dead.
// No count ever crosses a clock domain while it can change: only one toggling bit does, and the
// count has been still for most of a gate time when the other side looks at it.
module clk_meter #(
    parameter int GATE = 1_000_000
) (
    input  logic        ref_clk,
    input  logic        meas_clk,
    input  logic        bus_clk,
    output logic [23:0] edges,
    output logic [7:0]  updates
);

  localparam int W = $clog2(GATE);

  logic [W-1:0] gate_div = '0;
  logic         gate_flip = 1'b0;  // changes once every GATE clocks
  logic [23:0]  held = '0;
  logic         held_flip = 1'b0;  // changes when `held` has a new count
  (* ASYNC_REG = "TRUE" *) logic [2:0] held_sync = '0;

  initial {edges, updates} = '0;

  always_ff @(posedge ref_clk) begin
    if (gate_div == W'(GATE - 1)) begin
      gate_div  <= '0;
      gate_flip <= ~gate_flip;
    end else begin
      gate_div <= gate_div + 1'b1;
    end
  end

  // At each flip of the gate, keep the count and start again. This clock edge belongs to the new
  // count, so that starts at 1. Start at 0 and every result is one too small.
  logic [23:0] count = '0;
  (* ASYNC_REG = "TRUE" *) logic [2:0] gate_sync = '0;
  always_ff @(posedge meas_clk) begin
    gate_sync <= {gate_sync[1:0], gate_flip};
    if (gate_sync[2] != gate_sync[1]) begin
      held      <= count;
      held_flip <= ~held_flip;
      count     <= 24'd1;
    end else begin
      count <= count + 1'b1;
    end
  end

  always_ff @(posedge bus_clk) begin
    held_sync <= {held_sync[1:0], held_flip};
    if (held_sync[2] != held_sync[1]) begin
      edges   <= held;
      updates <= updates + 1'b1;
    end
  end

endmodule
