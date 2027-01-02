// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fir_symmetric: a systolic FIR that uses H[k] = H[N-1-k]. The pre-adder sums the two
// samples that share a coefficient, so N taps need N/2 multipliers.
// RFSoC University, F4 module 3 (reference answer). Latency N/2 + 4.
module fir_symmetric
  import fir_pkg::*;
(
    input  logic                    clk,
    input  logic signed [15:0]      x,
    output logic signed [OUT_W-1:0] y
);
  localparam int M = N / 2;                        // multipliers
  // Tap k needs the sample N-1-2k clocks older than the one in a2[k]. That one is
  // already 2k+2 clocks old, so the other is N+1 clocks old for every k: N registers
  // here and one in d1.
  localparam int MIRROR = N;
  logic signed [15:0] line [0:MIRROR-1];           // delays x for the other half of the taps
  logic signed [15:0] a1 [0:M-1];
  logic signed [15:0] a2 [0:M-1];
  logic signed [15:0] d1 [0:M-1];
  logic signed [16:0] ad [0:M-1];
  logic signed [32:0] m [0:M-1];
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
