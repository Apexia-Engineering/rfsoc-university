// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// meta_ff: a flip-flop whose simulation misbehaves the way hardware can.
// RFSoC University, F6 module 9. Given.
//
// When d changes within WINDOW_PS of a clock edge, each bit independently
// settles to its old or its new value, chosen at random. Real hardware does
// this over a window far narrower than a picosecond; widen it here so that a
// bug which takes a month to appear in the lab appears in a second.
//
// WINDOW_PS = 0 gives an ordinary flip-flop, which is what synthesis builds.
// Limits of the model: it picks a value, it does not stay undecided. Module 9
// explains what the synchronizer's second flip-flop is for.

module meta_ff #(
    parameter int WIDTH = 1,
    parameter int WINDOW_PS = 0,
    parameter int SEED = 1
) (
    input  logic             clk,
    input  logic [WIDTH-1:0] d,
    output logic [WIDTH-1:0] q
);

  initial q = '0;

`ifndef SYNTHESIS
  if (WINDOW_PS > 0) begin : gen_inject
    for (genvar i = 0; i < WIDTH; i++) begin : gen_bit
      realtime t_change, t_edge;
      logic d_now, d_before, at_edge;
      int   state;

      initial begin
        t_change = -1.0e6;
        d_now    = 1'b0;
        d_before = 1'b0;
        state    = SEED * 7919 + i * 104729;
      end

      always @(d[i]) begin
        d_before = d_now;
        d_now    = d[i];
        t_change = $realtime;
      end

      always @(posedge clk) begin
        t_edge  = $realtime;
        at_edge = d[i];
        #(WINDOW_PS * 1ps);
        if (t_change >= t_edge - WINDOW_PS * 1ps) q[i] = ($random(state) & 32'd64) != 0 ? d_now : d_before;
        else q[i] = at_edge;
      end
    end
  end else
`endif
  begin : gen_plain
    always_ff @(posedge clk) q <= d;
  end

endmodule
