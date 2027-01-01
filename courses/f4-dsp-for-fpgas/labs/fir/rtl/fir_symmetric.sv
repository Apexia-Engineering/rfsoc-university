// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fir_symmetric: a systolic FIR that uses H[k] = H[N-1-k]. The pre-adder sums the two
// samples that share a coefficient, so N taps need N/2 multipliers.
// RFSoC University, F4 module 3.
//
// The structure is complete, but two numbers in it are wrong:
//   1. MIRROR, the length of the delay line that feeds the D ports. Work out how old
//      the sample in a2[k] is, how much older its partner must be, and count the
//      registers the partner passes through after the delay line.
//   2. The width of the pre-adder's result.
// The tests tell you which one you are looking at. Latency N/2 + 4.
module fir_symmetric
  import fir_pkg::*;
(
    input  logic                    clk,
    input  logic signed [15:0]      x,
    output logic signed [OUT_W-1:0] y
);
  localparam int M = N / 2;                        // multipliers
  localparam int MIRROR = N / 2;                   // your number
  logic signed [15:0] line [0:MIRROR-1];           // delays x for the other half of the taps
  logic signed [15:0] a1 [0:M-1];
  logic signed [15:0] a2 [0:M-1];
  logic signed [15:0] d1 [0:M-1];
  logic signed [15:0] ad [0:M-1];
  logic signed [31:0] m [0:M-1];
  logic signed [OUT_W-1:0] s [0:M-1];

  always_ff @(posedge clk) begin
    for (int k = 0; k < MIRROR; k++) line[k] <= (k == 0) ? x : line[k-1];
    for (int k = 0; k < M; k++) begin
      a1[k] <= (k == 0) ? x : a2[k-1];             // AREG = 2, and the A cascade
      a2[k] <= a1[k];
      d1[k] <= line[MIRROR-1];                     // DREG: the same sample goes to every slice
      ad[k] <= a2[k] + d1[k];                      // ADREG: two samples share one multiplier
      m[k]  <= ad[k] * $signed(H[16*k+:16]);
      s[k]  <= OUT_W'(m[k]) + ((k == 0) ? '0 : s[k-1]);
    end
  end

  assign y = s[M-1];
endmodule
