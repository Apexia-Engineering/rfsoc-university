// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The last two stages of the FFT, block lengths L = 4 and L = 2. The same
// butterfly and rounding as fft_stage, but the only twiddles left are 1 and -j,
// and multiplying by -j is a swap and a sign change, so there is no multiplier.
// The feedback memory is one or two registers. Latency: L/2 samples plus 3 clocks.

`default_nettype none

module fft_stage_last #(
  parameter int L = 4                                // 4 or 2
) (
  input  wire logic               clk,
  input  wire logic               rst,
  input  wire logic               in_valid,
  input  wire logic               in_sof,
  input  wire logic signed [23:0] in_re,
  input  wire logic signed [23:0] in_im,
  output logic                    out_valid,
  output logic                    out_sof,
  output logic signed [23:0]      out_re,
  output logic signed [23:0]      out_im
);

  localparam int D  = L / 2;
  localparam int AW = $clog2(L);

  logic [AW-1:0]      last, k;                       // place in the block: previous and current sample
  logic               framed, second;
  logic signed [24:0] mem_re [0:D-1];
  logic signed [24:0] mem_im [0:D-1];
  logic signed [24:0] old_re, old_im;

  assign k      = in_sof ? '0 : last + 1'b1;
  assign second = k[AW-1];
  assign old_re = mem_re[D-1];
  assign old_im = mem_im[D-1];

  // Clock 1: butterfly and feedback, both only when a sample arrives
  logic               v1, v2, s1, s2, turn1;
  logic signed [24:0] b_re, b_im, t_re, t_im;

  always_ff @(posedge clk) begin
    v1 <= in_valid;
    s1 <= in_valid & (in_sof | framed) & (k == AW'(D));
    if (in_valid) begin
      last   <= k;
      framed <= in_sof | (framed & (k != '0));
      for (int i = 1; i < D; i++) begin
        mem_re[i] <= mem_re[i-1];
        mem_im[i] <= mem_im[i-1];
      end
      mem_re[0] <= second ? old_re - 25'(in_re) : 25'(in_re);
      mem_im[0] <= second ? old_im - 25'(in_im) : 25'(in_im);
      b_re      <= second ? old_re + 25'(in_re) : old_re;
      b_im      <= second ? old_im + 25'(in_im) : old_im;
      turn1     <= (L == 4) && (k == AW'(1));        // the one difference that gets -j
    end
    if (rst) begin
      v1     <= 1'b0;
      s1     <= 1'b0;
      last   <= '0;
      framed <= 1'b0;
    end
  end

  // Clock 2: times -j, (a + jb)(-j) = b - ja
  always_ff @(posedge clk) begin
    v2   <= v1 & ~rst;
    s2   <= s1 & ~rst;
    t_re <= turn1 ? b_im : b_re;
    t_im <= turn1 ? -b_re : b_im;
  end

  // Clock 3: divide by 2, half to even
  logic signed [23:0] r_re, r_im;
  round_even #(.IN_W(25), .SHIFT(1), .OUT_W(24)) u_round_re (.plus_half(t_re + 25'sd1), .rounded(r_re));
  round_even #(.IN_W(25), .SHIFT(1), .OUT_W(24)) u_round_im (.plus_half(t_im + 25'sd1), .rounded(r_im));

  always_ff @(posedge clk) begin
    out_valid <= v2 & ~rst;
    out_sof   <= s2 & ~rst;
    out_re    <= r_re;
    out_im    <= r_im;
  end

endmodule

`default_nettype wire
