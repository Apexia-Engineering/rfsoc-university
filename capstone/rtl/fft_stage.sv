// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// One stage of a streaming radix-2 decimation-in-frequency FFT with single-path
// delay feedback, for block lengths L from 8 up. One sample per clock in and out.
//
// A block of L samples arrives as a (first half) then b (second half):
//
//   while a arrives:  store a,       send the stored (a - b) of the last block times W
//   while b arrives:  store a - b,   send a + b
//
//   sum        out = (a + b) / 2
//   difference out = (a - b) / 2 * W_L^k,   W_L^k = exp(-j 2 pi k / L),  k = 0 to L/2 - 1
//
// so one RAM of L/2 words does all the remembering. Each output is rounded once,
// half to even, from the full-length product: one rounding per stage.
//
// Every clock with in_valid high moves the stage one step. Samples carry a valid
// bit through the pipeline, so gaps in the input stretch the output and change
// nothing else. Latency: L/2 samples plus 8 clocks.

`default_nettype none

module fft_stage #(
  parameter int L = 4096                             // block length, a power of two, 8 or more
) (
  input  wire logic               clk,
  input  wire logic               rst,
  input  wire logic               in_valid,
  input  wire logic               in_sof,            // this sample is number 0 of a frame
  input  wire logic signed [23:0] in_re,
  input  wire logic signed [23:0] in_im,
  output logic                    out_valid,
  output logic                    out_sof,
  output logic signed [23:0]      out_re,
  output logic signed [23:0]      out_im
);

  localparam int D  = L / 2;
  localparam int AW = $clog2(D);
  localparam logic signed [17:0] ONE = 18'sd65536;   // 1.0 in Q2.16, exact

  // ------------------------------------------------------------------ twiddles
  // Q2.16, rounded to nearest. {imaginary, real}
  logic [35:0] rom [0:D-1];
`ifdef SPECTRUM_TABLE_FILES
  // twLLLL.mem, written by `make tables`
  localparam logic [79:0] FILE = {"tw", 8'(48 + L / 1000), 8'(48 + L / 100 % 10),
                                  8'(48 + L / 10 % 10), 8'(48 + L % 10), ".mem"};
  initial $readmemh(FILE, rom);
`else
  `define TW(x) $rtoi(65536.0 * (x) + (((x) >= 0.0) ? 0.5 : -0.5))
  localparam real TWO_PI = 6.283185307179586476925;
  initial begin
    for (int b = 0; b < (D + 15) / 16; b++)
      for (int j = 0; j < 16 && j < D; j++)
        rom[16*b + j] = {18'(`TW(-$sin(TWO_PI * (16*b + j) / L))),
                         18'(`TW( $cos(TWO_PI * (16*b + j) / L)))};
  end
  `undef TW
`endif

  // ------------------------------------------------- clock 1: number the sample
  logic [7:1]         valid;
  logic [7:2]         sof;
  logic [AW:0]        k1, k2, k3;                    // place in the block; the top bit says "second half"
  logic [AW-1:0]      k4;
  logic               framed;                        // the block now arriving began with in_sof
  logic signed [23:0] re1, re2, re3, im1, im2, im3;

  always_ff @(posedge clk) begin
    valid <= {valid[6:1], in_valid};
    // The frame's first output is its first sum, L/2 samples after its first input.
    sof   <= {sof[6:2], valid[1] & framed & (k1 == {1'b1, AW'(0)})};
    if (in_valid) begin
      k1     <= in_sof ? '0 : k1 + 1'b1;
      framed <= in_sof | (framed & (k1 != '1));
    end
    if (rst) begin
      valid  <= '0;
      sof    <= '0;
      k1     <= '0;
      framed <= 1'b0;
    end
    k2 <= k1;
    k3 <= k2;
    k4 <= k3[AW-1:0];
    {re3, re2, re1} <= {re2, re1, in_re};
    {im3, im2, im1} <= {im2, im1, in_im};
  end

  // --------------------- clocks 2, 3: the feedback RAM and the twiddle ROM read
  logic signed [24:0] old_re, old_im, new_re, new_im;
  logic [35:0]        tw2, tw3;

  sdp_ram #(.DEPTH(D), .WIDTH(50)) u_ram (
    .clk(clk), .we(valid[4]), .waddr(k4), .wdata({new_im, new_re}),
    .raddr(k1[AW-1:0]), .rdata({old_im, old_re})
  );

  always_ff @(posedge clk) begin
    tw2 <= rom[k1[AW-1:0]];
    tw3 <= tw2;
  end

  // ------------------------------------------------------- clock 4: the butterfly
  logic signed [24:0] b_re, b_im;
  logic signed [17:0] w_re, w_im;

  always_ff @(posedge clk) begin
    if (k3[AW]) begin                                // b is arriving; old is a
      b_re   <= old_re + 25'(re3);
      b_im   <= old_im + 25'(im3);
      new_re <= old_re - 25'(re3);
      new_im <= old_im - 25'(im3);
      w_re   <= ONE;
      w_im   <= '0;
    end else begin                                   // a is arriving; old is a - b of the last block
      b_re   <= old_re;
      b_im   <= old_im;
      new_re <= 25'(re3);
      new_im <= 25'(im3);
      w_re   <= signed'(tw3[17:0]);
      w_im   <= signed'(tw3[35:18]);
    end
  end

  // ------------------------- clocks 5 to 7: complex multiply, four DSP slices
  // The second product of each pair runs one clock behind the first, so each
  // pair can use the dedicated cascade wires between DSP slices.
  logic signed [42:0] m_rr, m_ri, m_ii, m_ir;
  logic signed [24:0] b_im5;
  logic signed [17:0] w_re5, w_im5;
  logic signed [43:0] p_rr, p_ri, p_re, p_im;
  localparam logic signed [43:0] HALF = 44'sd65536;  // half of bit 17, the last bit that stays

  always_ff @(posedge clk) begin
    m_rr  <= b_re * w_re;
    m_ri  <= b_re * w_im;
    b_im5 <= b_im;
    w_re5 <= w_re;
    w_im5 <= w_im;

    p_rr  <= 44'(m_rr) + HALF;
    p_ri  <= 44'(m_ri) + HALF;
    m_ii  <= b_im5 * w_im5;
    m_ir  <= b_im5 * w_re5;

    p_re  <= p_rr - 44'(m_ii);
    p_im  <= p_ri + 44'(m_ir);
  end

  // ---------- clock 8: divide by 2 and drop the 16 twiddle bits, one rounding
  logic signed [23:0] r_re, r_im;
  round_even #(.IN_W(44), .SHIFT(17), .OUT_W(24)) u_round_re (.plus_half(p_re), .rounded(r_re));
  round_even #(.IN_W(44), .SHIFT(17), .OUT_W(24)) u_round_im (.plus_half(p_im), .rounded(r_im));

  always_ff @(posedge clk) begin
    out_re    <= r_re;
    out_im    <= r_im;
    out_valid <= valid[7] & ~rst;
    out_sof   <= sof[7] & ~rst;
  end

endmodule

`default_nettype wire
