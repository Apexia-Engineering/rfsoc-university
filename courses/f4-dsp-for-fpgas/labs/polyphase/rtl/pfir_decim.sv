// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// pfir_decim: a 64-tap FIR that only computes the outputs it keeps. Each of the K
// multipliers serves M taps, one per clock, and an accumulator adds up the M turns.
// RFSoC University, F4 module 4.
//
// One line is wrong. An output ends with the newest sample of its block, and the
// newest sample belongs with H[0]. Work out which coefficient the sample that
// arrives first (t = 0) needs, and fix phase. The DC test passes already: find out
// why it cannot see this bug.
module pfir_decim
  import pfir_pkg::*;
#(
    parameter int M = 4                            // decimation, a power of two
) (
    input  logic                    clk,
    input  logic                    rst,
    input  logic signed [15:0]      x,             // one sample every clock
    output logic signed [OUT_W-1:0] y,
    output logic                    y_valid        // one clock in every M
);
  localparam int K = TAPS / M;                     // multipliers
  localparam int P_W = $clog2(M);

  logic [P_W-1:0] t;                               // which sample of the block x is
  logic [P_W-1:0] phase;                           // which coefficient of each group it needs
  logic signed [15:0] line [0:(K-1)*M];            // line[j*M] is x, j*M clocks later
  logic signed [15:0] c [0:K-1];
  logic signed [31:0] m [0:K-1];
  logic signed [OUT_W-1:0] sum, s, acc;
  logic [2:0] first, last;                         // block markers, delayed with the data

  assign phase = t;                                // your line

  always_comb begin
    sum = '0;
    for (int j = 0; j < K; j++) sum = sum + OUT_W'(m[j]);
  end

  always_ff @(posedge clk) begin
    for (int i = 0; i <= (K - 1) * M; i++) line[i] <= (i == 0) ? x : line[i-1];
    for (int j = 0; j < K; j++) begin
      c[j] <= $signed(H[16*(j*M+int'(phase))+:16]);  // a small ROM per multiplier
      m[j] <= line[j*M] * c[j];
    end
    s   <= sum;
    acc <= first[2] ? s : acc + s;                 // M sums make one output
    if (rst) begin
      t     <= '0;
      first <= '0;
      last  <= '0;
    end else begin
      t     <= t + 1'b1;
      first <= {first[1:0], t == '0};
      last  <= {last[1:0], &t};
    end
    y_valid <= last[2] & ~rst;
  end

  assign y = acc;
endmodule
