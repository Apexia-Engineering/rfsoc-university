// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fir_transposed: the delay line sits between the adders, so each clock period holds
// one addition. The price is that one register drives every multiplier.
// RFSoC University, F4 module 3. Latency 3.
module fir_transposed
  import fir_pkg::*;
(
    input  logic                    clk,
    input  logic signed [15:0]      x,
    output logic signed [OUT_W-1:0] y
);
  logic signed [15:0] x1;
  logic signed [31:0] m [0:N-1];
  logic signed [OUT_W-1:0] s [0:N-1];

  always_ff @(posedge clk) begin
    x1 <= x;                                       // fans out to all N multipliers
    for (int k = 0; k < N; k++) begin
      m[k] <= x1 * $signed(H[16*k+:16]);
      s[k] <= OUT_W'(m[k]) + ((k == N - 1) ? '0 : s[k+1]);
    end
  end

  assign y = s[0];
endmodule
