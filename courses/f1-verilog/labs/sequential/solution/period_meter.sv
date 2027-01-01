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

  always_ff @(posedge clk) begin
    if (rst) begin
      sig_q   <= 1'b1;  // as if sig had been high, so the first edge needs a low first
      running <= 1'b0;
      count   <= '0;
      period  <= '0;
      valid   <= 1'b0;
    end else begin
      sig_q <= sig;
      valid <= 1'b0;  // the default: overridden below for one clock per period
      if (rise) begin
        running <= 1'b1;
        count   <= {{(BITS - 1) {1'b0}}, 1'b1};  // the next cycle is number 1 of the new period
        if (running) begin
          period <= count;
          valid  <= 1'b1;
        end
      end else if (count != '1) begin
        count <= count + 1'b1;
      end
    end
  end

endmodule
