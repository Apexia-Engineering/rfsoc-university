// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fir_direct: the direct form, drawn the way textbooks draw it. A delay line holds
// the last N samples, every tap multiplies at once, and one big adder sums the
// products in a single clock. RFSoC University, F4 module 3. Latency 3.
module fir_direct
  import fir_pkg::*;
(
    input  logic                    clk,
    input  logic signed [15:0]      x,
    output logic signed [OUT_W-1:0] y
);
  logic signed [15:0] d [0:N-1];
  logic signed [31:0] m [0:N-1];
  logic signed [OUT_W-1:0] sum;

  always_ff @(posedge clk) begin
    for (int k = 0; k < N; k++) begin
      d[k] <= (k == 0) ? x : d[k-1];
      m[k] <= d[k] * $signed(H[16*k+:16]);
    end
    y <= sum;
  end

  // N numbers added between two registers: this is the path that limits the clock.
  always_comb begin
    sum = '0;
    for (int k = 0; k < N; k++) sum = sum + OUT_W'(m[k]);
  end
endmodule
