// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// round_sat: drop SHIFT bits with convergent rounding (an exact half goes to the
// even neighbour), then clamp to OUT_W bits. RFSoC University, F4 module 1
// (reference answer). One clock of latency.
module round_sat #(
    parameter int IN_W  = 16,
    parameter int SHIFT = 4,
    parameter int OUT_W = 8
) (
    input  logic                    clk,
    input  logic signed [IN_W-1:0]  din,
    output logic signed [OUT_W-1:0] dout,
    output logic                    ovf    // this sample was clamped
);
  localparam int Q_W = IN_W - SHIFT + 1;   // one bit more, because rounding up can carry
  localparam logic [SHIFT-1:0] HALF = {1'b1, {(SHIFT - 1) {1'b0}}};

  logic signed [IN_W:0] sum;
  logic signed [Q_W-1:0] q;
  logic tie;
  logic fits;

  always_comb begin
    sum  = {din[IN_W-1], din} + {{(IN_W + 1 - SHIFT) {1'b0}}, HALF};
    tie  = (din[SHIFT-1:0] == HALF);
    q    = sum[IN_W:SHIFT];
    q[0] = q[0] & ~tie;                    // half way: clear the last bit, so the result is even
    // The value fits if every bit above the output's sign bit is a copy of it.
    fits = (&q[Q_W-1:OUT_W-1]) | ~(|q[Q_W-1:OUT_W-1]);
  end

  always_ff @(posedge clk) begin
    ovf <= ~fits;
    if (fits) dout <= q[OUT_W-1:0];
    else dout <= {q[Q_W-1], {(OUT_W - 1) {~q[Q_W-1]}}};  // 0111...1 or 1000...0
  end
endmodule
