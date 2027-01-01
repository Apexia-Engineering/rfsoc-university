// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fir_systolic: data and partial sums both move one DSP slice at a time, so no net is
// longer than the hop to the next slice. Each tap delays the data by two clocks and
// the sum by one. RFSoC University, F4 module 3. Latency N + 3.
module fir_systolic
  import fir_pkg::*;
(
    input  logic                    clk,
    input  logic signed [15:0]      x,
    output logic signed [OUT_W-1:0] y
);
  logic signed [15:0] a1 [0:N-1];
  logic signed [15:0] a2 [0:N-1];
  logic signed [31:0] m [0:N-1];
  logic signed [OUT_W-1:0] s [0:N-1];

  always_ff @(posedge clk) begin
    for (int k = 0; k < N; k++) begin
      a1[k] <= (k == 0) ? x : a2[k-1];             // the A cascade, ACIN to ACOUT
      a2[k] <= a1[k];
      m[k]  <= a2[k] * $signed(H[16*k+:16]);
      s[k]  <= OUT_W'(m[k]) + ((k == 0) ? '0 : s[k-1]);  // the P cascade, PCIN to PCOUT
    end
  end

  assign y = s[N-1];
endmodule
