// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Multiplies each sample by a periodic Hann window, w[n] = 0.5 - 0.5 cos(2 pi n / N).
//
//   sample Q1.15  x  window Q0.16 (unsigned)  ->  31 fraction bits
//   rounded to the FFT's 24-bit Q2.22         ->  22 fraction bits
//
// The ROM is filled at elaboration from $cos, so there is no file to find. That is
// arithmetic on reals, which not every synthesizer accepts: define SPECTRUM_TABLE_FILES
// and run `make tables` for one that does not.

`default_nettype none

module hann_window #(
  parameter int N = 4096
) (
  input  wire logic               clk,
  input  wire logic               rst,
  input  wire logic               in_valid,
  input  wire logic               in_sof,
  input  wire logic [15:0]        in_index,
  input  wire logic signed [15:0] in_i,
  input  wire logic signed [15:0] in_q,
  output logic                    out_valid,
  output logic                    out_sof,
  output logic signed [23:0]      out_re,
  output logic signed [23:0]      out_im
);

  localparam int AW      = $clog2(N);
  localparam int LATENCY = 6;

  // round(65536 w), held at 65535 near the middle, where w reaches 1 and Q0.16 stops just short.
  (* rom_style = "block" *) logic [15:0] rom [0:N-1];
`ifdef SPECTRUM_TABLE_FILES
  // hannNNNN.mem, written by `make tables`
  localparam logic [95:0] FILE = {"hann", 8'(48 + N / 1000), 8'(48 + N / 100 % 10),
                                  8'(48 + N / 10 % 10), 8'(48 + N % 10), ".mem"};
  initial $readmemh(FILE, rom);
`else
  // Two nested loops, because Yosys stops unrolling one loop at 4000 passes.
  `define HANN(n) $rtoi(65536.0 * (0.5 - 0.5 * $cos(TWO_PI * (n) / N)) + 0.5)
  localparam real TWO_PI = 6.283185307179586476925;
  initial begin
    for (int b = 0; b < N / 16; b++)
      for (int j = 0; j < 16; j++)
        rom[16*b + j] = 16'(`HANN(16*b + j) - (`HANN(16*b + j) >> 16));
  end
  `undef HANN
`endif

  logic [LATENCY-1:0] valid, sof;
  always_ff @(posedge clk) begin
    valid <= {valid[LATENCY-2:0], in_valid};
    sof   <= {sof[LATENCY-2:0], in_sof};
    if (rst) begin
      valid <= '0;
      sof   <= '0;
    end
  end
  assign out_valid = valid[LATENCY-1];
  assign out_sof   = sof[LATENCY-1];

  logic [15:0]        w1, w2, w3;
  logic signed [15:0] i1, i2, i3, q1, q2, q3;
  logic signed [32:0] mi, mq, pi, pq;

  always_ff @(posedge clk) begin
    // 1, 2: ROM read and its output register. 3: the DSP's input registers.
    w1 <= rom[in_index[AW-1:0]];
    w2 <= w1;
    w3 <= w2;
    {i3, i2, i1} <= {i2, i1, in_i};
    {q3, q2, q1} <= {q2, q1, in_q};
    // 4: multiply. 5: add half of the last bit that stays. Both fit in the same DSP.
    mi <= i3 * $signed({1'b0, w3});
    mq <= q3 * $signed({1'b0, w3});
    pi <= mi + 33'sd256;
    pq <= mq + 33'sd256;
    // 6: drop 9 bits.
    out_re <= 24'(rounded_i);
    out_im <= 24'(rounded_q);
  end

  logic signed [23:0] rounded_i, rounded_q;
  round_even #(.IN_W(33), .SHIFT(9), .OUT_W(24)) u_round_i (.plus_half(pi), .rounded(rounded_i));
  round_even #(.IN_W(33), .SHIFT(9), .OUT_W(24)) u_round_q (.plus_half(pq), .rounded(rounded_q));

  generate
    if (AW < 16) begin : g_unused
      logic unused;
      assign unused = ^in_index[15:AW];
    end
  endgenerate

endmodule

`default_nettype wire
