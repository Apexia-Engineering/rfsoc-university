// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// period_meter: counts the clocks from one rising edge of sig to the next.
// This is how a simple frequency counter works: f_sig = f_clk / period.
//
//   - period changes, and valid is high for one clock, in the cycle after a rising edge of sig.
//   - The first rising edge after reset only starts the count. Nothing is measured yet.
//   - A rising edge means sig was seen low and is now high. If sig is high when reset ends,
//     that is not an edge.
//   - If sig stops, the count stays at its largest value, all ones. It must not wrap to 0.
//
// sig must already be synchronized to clk.

module period_meter #(
    parameter int BITS = 16
) (
    input  logic            clk,
    input  logic            rst,     // synchronous, active high
    input  logic            sig,
    output logic [BITS-1:0] period,
    output logic            valid
);

  logic            sig_q;    // sig, one clock ago
  logic            rise;     // high in the cycle where sig has just gone high
  logic            running;  // at least one edge has been seen since reset
  logic [BITS-1:0] count;

  assign rise = sig && !sig_q;

  // TODO: one always_ff block for sig_q, running, count, period and valid.
  // Two questions decide whether this works:
  //   What must sig_q be after reset?
  //   At an edge, what must count restart from, so that a period of 5 clocks reads 5?
  assign sig_q   = 1'b0;
  assign running = 1'b0;
  assign count   = '0;
  assign period  = count;
  assign valid   = rise && running;

endmodule
